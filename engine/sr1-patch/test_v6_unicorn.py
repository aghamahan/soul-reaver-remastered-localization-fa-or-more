#!/usr/bin/env python3
"""Offline Unicorn test of sr1-v6-fix.prx: PH0=X, PH1=R, stack=RW.

Covers: transform strings, lookup translation/safety, NULL-string guard
at draw/width entries (v5 crash site), stack-buffer lifetime across the
original call (trampoline stubbed in emulator memory), lookup page arg
preservation for non-PUA / zeroing for PUA.
"""
import json, pathlib, re, struct
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_EXEC, UC_PROT_READ, UC_PROT_WRITE
from unicorn.x86_const import (UC_X86_REG_RSP, UC_X86_REG_RDI, UC_X86_REG_RSI,
    UC_X86_REG_RDX, UC_X86_REG_RCX, UC_X86_REG_R8, UC_X86_REG_RAX)
ENG = pathlib.Path(__file__).resolve().parent.parent
lay = json.loads((ENG/'patch/v6_layout.json').read_text())['v6-fix']
E = lay['entries']
ENTRY_VA = lay['layout']['.text.entry']
# tramp offsets within .text.entry (nm blob3.o, v6-fix build)
TRAMP = {'draw': ENTRY_VA + 0x1a5, 'width': ENTRY_VA + 0x1b0,
         'lookup': ENTRY_VA + 0x1bb}
d = (ENG/'sr1-v6-fix.prx').read_bytes()

def fresh():
    uc = Uc(UC_ARCH_X86, UC_MODE_64)
    uc.mem_map(0, 0x1ac000, UC_PROT_EXEC)                 # PH0 X only
    uc.mem_write(0, d[0x4000:0x4000+0x1ac000])
    uc.mem_map(0x1ac000, 0x80000, UC_PROT_READ)           # PH1 R only
    uc.mem_write(0x1ac000, d[0x1b0000:0x1b0000+0x80000])
    uc.mem_map(0x70000000, 0x10000, UC_PROT_READ | UC_PROT_WRITE)
    uc.mem_map(0x60000000, 0x1000, UC_PROT_EXEC)
    return uc

STACK, SENT, IN, BUF = 0x70000000, 0x60000000, 0x70008000, 0x70009000

def call(uc, addr, rdi=0, rsi=0, rdx=0, rcx=0, r8=0):
    rsp = STACK + 0x7000
    uc.mem_write(rsp, struct.pack('<Q', SENT))
    uc.reg_write(UC_X86_REG_RSP, rsp)
    uc.reg_write(UC_X86_REG_RDI, rdi)
    uc.reg_write(UC_X86_REG_RSI, rsi)
    uc.reg_write(UC_X86_REG_RDX, rdx)
    uc.reg_write(UC_X86_REG_RCX, rcx)
    uc.reg_write(UC_X86_REG_R8, r8)
    uc.emu_start(addr, SENT, count=400000)
    assert uc.reg_read(UC_X86_REG_RSP) == rsp + 8, 'rsp not restored'
    return uc.reg_read(UC_X86_REG_RAX)

uc = fresh()
def transform(s):
    uc.mem_write(IN, s.encode() + b'\0')
    uc.mem_write(BUF, b'\0' * 4096)
    ret = call(uc, E['fa_transform'], IN, BUF, 4096)
    if ret == IN:
        return None
    assert ret == BUF, hex(ret)
    return bytes(uc.mem_read(BUF, 4096)).split(b'\0')[0].decode()

tests = ['سلام', 'می‌شناسم', 'کین خدای گشاینده است', 'حفظ فضا عظیم',
         'نگه داشتن برای پرواز', 'نیرویت', 'برای پرش بلند',
         'سلام Raziel 123 خدای کهن', 'سلام\nخدای کهن',
         'نگه داشتن <CROSS> برای پرواز', 'Hello', '']
for s in tests:
    out = transform(s)
    if s in ('Hello', ''):
        assert out is None, out
        print(repr(s), '-> unchanged OK'); continue
    assert out is not None and any(0xE000 <= ord(c) < 0xE200 for c in out)
    print(repr(s), '->', [hex(ord(c)) for c in out])
assert 'Raziel 123' in transform('سلام Raziel 123 خدای کهن')
assert '\n' in transform('سلام\nخدای کهن')
assert '<CROSS>' in transform('نگه داشتن <CROSS> برای پرواز')
# NULL / empty transform input
assert call(uc, E['fa_transform'], 0, BUF, 4096) == 0

# lookup translation + safety
tables = (ENG/'patch/tables.h').read_text()
nlet = int(re.search(r'#define NLET (\d+)', tables).group(1))
lig = 0xE000 + nlet*4
assert call(uc, E['hook_lookup_cp'], lig, 15) == 69
assert call(uc, E['hook_lookup_cp'], lig, 0) == 946
assert call(uc, E['hook_lookup_cp'], ord('A'), 15) == ord('A')      # non-PUA
assert call(uc, E['hook_lookup_cp'], 0xF000, 0) == 32               # unknown PUA -> space
assert call(uc, E['hook_lookup_cp'], 0x10FFFF, 0) == 0x10FFFF       # outside range
for cls in (15, 0):
    codes = [call(uc, E['hook_lookup_cp'], 0xE000+i, cls) for i in range(nlet*4)]
    assert all(c != 0 for c in codes)
    print('lookup class', cls, 'non-space', sum(1 for c in codes if c != 32),
          '/', len(codes))

# NULL guard at draw/width entries: must return 0, no crash, no original call
for name in ('blob_start', 'width_entry'):
    assert call(uc, E[name], 0, 2, 0, 0) == 0, name
    print(name, 'NULL guard OK')

# Buffer lifetime: stub tramp_draw/tramp_width in memory with
#   mov rax, rdi ; ret      (48 89 f8 c3)
# Entry must pass the transformed stack buffer and keep frame alive
# across the call; after return the buffer content is still readable.
for entry, tramp in (('blob_start', TRAMP['draw']),
                     ('width_entry', TRAMP['width'])):
    uc2 = fresh()
    uc2.mem_write(tramp, bytes.fromhex('4889f8c3'))
    uc2.mem_write(IN, 'سلام'.encode() + b'\0')
    ret = call(uc2, E[entry], IN, 2, 0, 0)
    assert ret != IN and ret != 0, (entry, hex(ret))
    out = bytes(uc2.mem_read(ret, 64)).split(b'\0')[0].decode()
    assert any(0xE000 <= ord(c) < 0xE200 for c in out), (entry, out)
    print(entry, 'buffer alive across original call ->',
          [hex(ord(c)) for c in out])

# Lookup entry: stub tramp_lookup with ret; check edi translation and
# r8 page preservation (non-PUA) vs zeroing (PUA).
uc3 = fresh()
uc3.mem_write(TRAMP['lookup'], b'\xc3')
call(uc3, E['lookup_entry'], lig, 0, 0, 15, 7)
assert uc3.reg_read(UC_X86_REG_RDI) == 69
assert uc3.reg_read(UC_X86_REG_R8) == 0, 'PUA page must be zeroed'
call(uc3, E['lookup_entry'], ord('A'), 0, 0, 15, 7)
assert uc3.reg_read(UC_X86_REG_RDI) == ord('A')
assert uc3.reg_read(UC_X86_REG_R8) == 7, 'non-PUA page must be preserved'
print('lookup_entry page-arg OK (PUA->0, non-PUA preserved)')

print('UNICORN V6 ALL OK (PH0=X PH1=R stack=RW, NULL guard, buffer lifetime)')
