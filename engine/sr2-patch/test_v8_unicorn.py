#!/usr/bin/env python3
"""SR2 v1 Unicorn XO test: PH0 EXEC-only, PH1 READ-only, stack RW.
Any data read from PH0 faults (v22d lesson)."""
import json, pathlib, struct
from unicorn import (Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_EXEC,
                     UC_PROT_READ, UC_PROT_WRITE, UC_HOOK_CODE)
from unicorn.x86_const import *
ENG = pathlib.Path(__file__).resolve().parent.parent
E = json.loads((ENG/'patch/v5_layout.json').read_text())['entries']
STACK, SENT, IN, BUF = 0x70000000, 0x60000000, 0x70008000, 0x70009000
d = (ENG/'sr2-v8.prx').read_bytes()
uc = Uc(UC_ARCH_X86, UC_MODE_64)
uc.mem_map(0, 0x584000, UC_PROT_EXEC)
uc.mem_write(0, d[0x4000:0x4000+0x584000])
uc.mem_map(0x584000, 0xfc000, UC_PROT_READ)
uc.mem_write(0x584000, d[0x588000:0x588000+0xfc000])
uc.mem_map(STACK, 0x10000, UC_PROT_READ|UC_PROT_WRITE)
uc.mem_map(SENT, 0x1000, UC_PROT_EXEC)

# trampoline addresses: find jmp targets in entry code via layout order
# tramp_layout/draw/width/lookup are last 4*11 bytes of .text.entry
lay = json.loads((ENG/'patch/v5_layout.json').read_text())['layout']
entry_base = lay['.text.entry']
# locate by scanning for jmp orig patterns
def find_tramp(orig6):
    for va in range(entry_base, entry_base+0x400):
        b = bytes(uc.mem_read(va, 11))
        if b[:6] == bytes.fromhex('554889e54157') and b[6] == 0xe9:
            rel, = struct.unpack_from('<i', b, 7)
            if va+11+rel == orig6: return va
    raise AssertionError(hex(orig6))
TRAMP = {k: find_tramp(v) for k, v in
         [('draw',0x581596),('width',0x580f86),('lookup',0x5829b6),
          ('layout',0x581ef6)]}
print('tramps', {k: hex(v) for k,v in TRAMP.items()})

calls = []
def on_tramp(uc_, address, size, data):
    rsp = uc_.reg_read(UC_X86_REG_RSP)
    ret, = struct.unpack('<Q', bytes(uc_.mem_read(rsp, 8)))
    rdi = uc_.reg_read(UC_X86_REG_RDI)
    s = bytes(uc_.mem_read(rdi, 1024)).split(b'\0')[0] if rdi else b''
    calls.append(dict(at=address, s=s.decode('utf-8','replace'),
                      rdi=rdi, rsi=uc_.reg_read(UC_X86_REG_RSI),
                      rdx=uc_.reg_read(UC_X86_REG_RDX),
                      rcx=uc_.reg_read(UC_X86_REG_RCX),
                      r8=uc_.reg_read(UC_X86_REG_R8)))
    uc_.reg_write(UC_X86_REG_RAX, 7)
    uc_.reg_write(UC_X86_REG_RSP, rsp+8)
    uc_.reg_write(UC_X86_REG_RIP, ret)
for va in TRAMP.values():
    uc.hook_add(UC_HOOK_CODE, on_tramp, begin=va, end=va)

def call(addr, rdi=0, rsi=0, rdx=0, rcx=0, r8=0, xmm=(0,0,0,0)):
    rsp = STACK+0x7000
    uc.mem_write(rsp, struct.pack('<Q', SENT))
    for reg, val in [(UC_X86_REG_RSP,rsp),(UC_X86_REG_RDI,rdi),
                     (UC_X86_REG_RSI,rsi),(UC_X86_REG_RDX,rdx),
                     (UC_X86_REG_RCX,rcx),(UC_X86_REG_R8,r8)]:
        uc.reg_write(reg, val)
    for reg, val in zip([UC_X86_REG_XMM0,UC_X86_REG_XMM1,
                         UC_X86_REG_XMM2,UC_X86_REG_XMM3], xmm):
        uc.reg_write(reg, struct.unpack('<Q', struct.pack('<fI', val, 0))[0])
    uc.emu_start(addr, SENT, count=2000000)
    assert uc.reg_read(UC_X86_REG_RSP) == rsp+8
    rax = uc.reg_read(UC_X86_REG_RAX) & 0xffffffff
    return rax-2**32 if rax >= 2**31 else rax

def put(s):
    uc.mem_write(IN, s.encode()+b'\0'); return IN

# transform Persian -> PUA visual, English unchanged
call(E['fa_transform'], put('سلام خدای کهن'), BUF, 4096)
out = bytes(uc.mem_read(BUF, 512)).split(b'\0')[0].decode()
assert any(0xE000 <= ord(c) < 0xE200 for c in out), out
print('transform OK', [hex(ord(c)) for c in out])
r = call(E['fa_transform'], put('Hello'), BUF, 4096)
assert r == IN
print('english passthrough OK')

LAYERS, COUNT = STACK+0x6000, STACK+0x6100
def lookup_full(cp, cls=1):
    uc.mem_write(LAYERS, b'\xee'*16); uc.mem_write(COUNT, struct.pack('<i',-7))
    adv = call(E['hook_lookup_full'], cp, cls, LAYERS, COUNT)
    layer = struct.unpack('<4i', bytes(uc.mem_read(LAYERS,16)))
    count, = struct.unpack('<i', bytes(uc.mem_read(COUNT,4)))
    return adv, layer, count
for pua in range(0xE000, 0xE000+161):
    adv, layer, count = lookup_full(pua)
    assert adv > 0 and count in (0,1), (hex(pua), adv)
assert lookup_full(0x633)[0] == 19
assert lookup_full(ord('A'))[0] == -1
print('PUA/logical lookup OK')

# lookup_entry: button private -> original cp page1; ASCII -> page0
BUTTONS = [32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,50,49,48,
           224,225,226,227,228,229,230,232,233,234,235,236,237,238]
for i, want in enumerate(BUTTONS):
    calls.clear()
    uc.mem_write(LAYERS, b'\0'*16); uc.mem_write(COUNT, struct.pack('<i',0))
    call(E['lookup_entry'], 0xE200+i, COUNT, LAYERS, 1, 9)
    assert len(calls)==1 and calls[0]['at']==TRAMP['lookup'], calls
    assert (calls[0]['rdi'] & 0xffffffff) == want, (i, calls)
    assert (calls[0]['r8'] & 0xffffffff) == 1, calls
print('button lookup_entry OK all 33')
for cp in (32, 33, 46, 65, 126, 169):
    calls.clear()
    call(E['lookup_entry'], cp, COUNT, LAYERS, 1, 1)
    assert len(calls)==1 and (calls[0]['r8'] & 0xffffffff)==0, (cp, calls)
    assert (calls[0]['rdi'] & 0xffffffff)==cp
print('literal ASCII page0 OK')

# reader_entry: index -> E200+idx, page 1, jumps to 0x581276 tail
# emulate with fake rbp frame; stop at 0x581276
for idx in (0, 1, 4, 16, 19, 26, 32):
    frame = STACK+0x5000; outp = STACK+0x5100
    uc.mem_write(frame-0x60, b'\0'*0x80)
    uc.mem_write(frame-0x48, struct.pack('<Q', 0x1111))
    uc.mem_write(frame-0x50, struct.pack('<Q', outp))
    uc.mem_write(frame-0x30, struct.pack('<Q', 0x2222))
    rsp = STACK+0x7000
    uc.mem_write(rsp, struct.pack('<Q', SENT))
    uc.reg_write(UC_X86_REG_RSP, rsp)
    uc.reg_write(UC_X86_REG_RBP, frame)
    uc.reg_write(UC_X86_REG_RBX, idx*40)
    uc.emu_start(E['reader_entry'], 0x581276, count=10000)
    val, = struct.unpack('<i', bytes(uc.mem_read(outp,4)))
    assert val == 0xE200+idx, (idx, hex(val))
    assert uc.reg_read(UC_X86_REG_RAX) & 0xffffffff == 1
    assert uc.reg_read(UC_X86_REG_R12) == 0x1111
    assert uc.reg_read(UC_X86_REG_RBX) == 0x2222
print('reader_entry OK')

# fa_layout centered Persian -> tramp_layout once, maxw 4096
calls.clear()
n = call(E['fa_layout'], put('اما این توان‌فرساست، ابتدا باید نیرویت کاملاً بازگردد.'),
         2, 0x1234, xmm=(0,100,0.58,460))
assert n==1 and len(calls)==1 and calls[0]['at']==TRAMP['draw'], calls
assert any(0xE000 <= ord(c) < 0xE200 for c in calls[0]['s'])
print('fa_layout centered OK')
calls.clear()
assert call(E['fa_layout'], put('Hello'), 2, 0, xmm=(0,0,0.58,460)) == -1
assert not calls
print('fa_layout english passthrough OK')
calls.clear()
n = call(E['fa_layout'], put('اما این توان‌فرساست، ابتدا باید نیرویت کاملاً بازگردد.'),
         0, 0x1234, xmm=(0,100,0.58,460))
assert n==1 and len(calls)==1 and calls[0]['at']==TRAMP['draw'], calls
print('fa_layout non-centered Persian OK (no orig layout frame)')
print('ALL SR2 v8 UNICORN XO TESTS PASS')
