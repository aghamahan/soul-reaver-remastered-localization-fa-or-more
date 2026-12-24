#!/usr/bin/env python3
"""Offline Unicorn test of sr1-fa-v5.prx: PH0=X, PH1=R, stack=RW."""
import json, pathlib, struct
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_EXEC, UC_PROT_READ, UC_PROT_WRITE
from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_RDI, UC_X86_REG_RSI, UC_X86_REG_RDX, UC_X86_REG_RAX
ENG = pathlib.Path(__file__).resolve().parent.parent
lay = json.loads((ENG/'patch/v5_layout.json').read_text())
E = lay['entries']
d = (ENG/'sr1-fa-v5.prx').read_bytes()
uc = Uc(UC_ARCH_X86, UC_MODE_64)
uc.mem_map(0, 0x1ac000, UC_PROT_EXEC)                 # PH0 X only
uc.mem_write(0, d[0x4000:0x4000+0x1ac000])
uc.mem_map(0x1ac000, 0x80000, UC_PROT_READ)           # PH1 R only
uc.mem_write(0x1ac000, d[0x1b0000:0x1b0000+0x80000])
STACK = 0x70000000
uc.mem_map(STACK, 0x10000, UC_PROT_READ | UC_PROT_WRITE)
SENT = 0x60000000
uc.mem_map(SENT, 0x1000, UC_PROT_EXEC)
IN, BUF = STACK + 0x8000, STACK + 0x9000

def call(addr, a1, a2=0, a3=0):
    rsp = STACK + 0x7000
    uc.mem_write(rsp, struct.pack('<Q', SENT))
    uc.reg_write(UC_X86_REG_RSP, rsp)
    uc.reg_write(UC_X86_REG_RDI, a1)
    uc.reg_write(UC_X86_REG_RSI, a2)
    uc.reg_write(UC_X86_REG_RDX, a3)
    uc.emu_start(addr, SENT, count=200000)
    return uc.reg_read(UC_X86_REG_RAX)

def transform(s):
    b = s.encode() + b'\0'
    uc.mem_write(IN, b)
    uc.mem_write(BUF, b'\0' * 4096)
    ret = call(E['fa_transform'], IN, BUF, 4096)
    if ret == IN:
        return None  # unchanged
    assert ret == BUF, hex(ret)
    out = bytes(uc.mem_read(BUF, 4096)).split(b'\0')[0]
    return out.decode()

tests = ['سلام', 'می‌شناسم', 'کین خدای گشاینده است', 'حفظ فضا عظیم',
         'نگه داشتن برای پرواز', 'نیرویت', 'برای پرش بلند',
         'سلام Raziel 123 خدای کهن', 'سلام\nخدای کهن',
         'نگه داشتن <CROSS> برای پرواز', 'Hello']
for s in tests:
    out = transform(s)
    if s == 'Hello':
        assert out is None, out
        print(repr(s), '-> unchanged OK'); continue
    assert out is not None
    cps = [hex(ord(c)) for c in out]
    assert any(0xE000 <= ord(c) < 0xE200 for c in out), (s, cps)
    print(repr(s), '->', cps)
# specifics
out = transform('سلام Raziel 123 خدای کهن')
assert 'Raziel 123' in out, [hex(ord(c)) for c in out]
out = transform('سلام\nخدای کهن'); assert '\n' in out
out = transform('نگه داشتن <CROSS> برای پرواز'); assert '<CROSS>' in out
# lookup hook: PUA ligature menu E=69, serif phi=946; sample letter maps
NLET_LIG = None
# find PUA_LIG from tables.h NLET
import re
tables = (ENG/'patch/tables.h').read_text()
nlet = int(re.search(r'#define NLET (\d+)', tables).group(1))
lig = 0xE000 + nlet*4
assert call(E['hook_lookup_cp'], lig, 15) == 69
assert call(E['hook_lookup_cp'], lig, 0) == 946
for cls in (15, 0):
    codes = [call(E['hook_lookup_cp'], 0xE000+i, cls) for i in range(nlet*4)]
    print('lookup class', cls, 'non-space', sum(1 for c in codes if c != 32),
          '/', len(codes))
print('UNICORN V5 ALL OK (PH0=X PH1=R stack=RW, no crash, tables read from PH1)')
