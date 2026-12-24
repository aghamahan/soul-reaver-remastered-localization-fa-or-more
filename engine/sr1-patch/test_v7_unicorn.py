#!/usr/bin/env python3
"""Offline Unicorn test of v7 variants: PH0=X, PH1=R, stack=RW."""
import json, pathlib, struct
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_EXEC, UC_PROT_READ, UC_PROT_WRITE
from unicorn.x86_const import (UC_X86_REG_RSP, UC_X86_REG_RDI, UC_X86_REG_RSI,
    UC_X86_REG_RDX, UC_X86_REG_RCX, UC_X86_REG_R8, UC_X86_REG_RAX)
ENG = pathlib.Path(__file__).resolve().parent.parent
LAY = json.loads((ENG / 'patch/v7_layout.json').read_text())
STACK, SENT, IN, BUF = 0x70000000, 0x60000000, 0x70008000, 0x70009000

def fresh(variant):
    d = (ENG / f'sr1-{variant}.prx').read_bytes()
    uc = Uc(UC_ARCH_X86, UC_MODE_64)
    uc.mem_map(0, 0x1ac000, UC_PROT_EXEC)
    uc.mem_write(0, d[0x4000:0x4000 + 0x1ac000])
    uc.mem_map(0x1ac000, 0x80000, UC_PROT_READ)
    uc.mem_write(0x1ac000, d[0x1b0000:0x1b0000 + 0x80000])
    uc.mem_map(STACK, 0x10000, UC_PROT_READ | UC_PROT_WRITE)
    uc.mem_map(SENT, 0x1000, UC_PROT_EXEC)
    return uc

def call(uc, addr, rdi=0, rsi=0, rdx=0, rcx=0, r8=0):
    rsp = STACK + 0x7000
    uc.mem_write(rsp, struct.pack('<Q', SENT))
    for reg, val in [(UC_X86_REG_RSP, rsp), (UC_X86_REG_RDI, rdi),
                     (UC_X86_REG_RSI, rsi), (UC_X86_REG_RDX, rdx),
                     (UC_X86_REG_RCX, rcx), (UC_X86_REG_R8, r8)]:
        uc.reg_write(reg, val)
    uc.emu_start(addr, SENT, count=600000)
    assert uc.reg_read(UC_X86_REG_RSP) == rsp + 8, 'rsp not restored'
    return uc.reg_read(UC_X86_REG_RAX)

# --- atlas variant: transform + clean lookup ---
E = LAY['v7-align-fix-atlasTTF']['entries']
uc = fresh('v7-align-fix-atlasTTF')
def transform(s):
    uc.mem_write(IN, s.encode() + b'\0'); uc.mem_write(BUF, b'\0' * 4096)
    ret = call(uc, E['fa_transform'], IN, BUF, 4096)
    if ret == IN: return None
    return bytes(uc.mem_read(BUF, 4096)).split(b'\0')[0].decode()
for s in ['سلام', 'می‌شناسم', 'حفظ فضا عظیم', 'نگه داشتن برای پرواز',
          'سلام Raziel 123 خدای کهن', 'نگه داشتن <CROSS> برای پرواز']:
    out = transform(s); assert out and any(0xE000 <= ord(c) < 0xE200 for c in out)
    print(repr(s), '->', [hex(ord(c)) for c in out])
assert transform('Hello') is None
assert call(uc, E['fa_transform'], 0, BUF, 4096) == 0

LAYERS, COUNT = STACK + 0x6000, STACK + 0x6100
def lookup_full(cp, cls):
    uc.mem_write(LAYERS, b'\xee' * 16); uc.mem_write(COUNT, struct.pack('<i', -7))
    adv = call(uc, E['hook_lookup_full'], cp, cls, LAYERS, COUNT); adv &= 0xffffffff; adv = adv - 2**32 if adv >= 2**31 else adv
    layer = struct.unpack('<4i', bytes(uc.mem_read(LAYERS, 16)))
    count, = struct.unpack('<i', bytes(uc.mem_read(COUNT, 4)))
    return adv, layer, count

# every PUA form: advance nonzero, layer count 0/1, quad geometry sane
atlas = json.loads((ENG / 'atlas-v7/atlas_v7.json').read_text())
geo = atlas['geo_patch']
for cls, key, base in [(15, 'menu', 0x227450), (1, 'serif', 0x1e1180)]:
    total = 0
    for pua in range(0xE000, 0xE000 + 161):
        adv, layer, count = lookup_full(pua, cls)
        assert adv > 0, (hex(pua), cls, adv)
        assert count in (0, 1)
        if count == 1:
            assert layer[3] == (4 if cls == 15 else 0)
            total += adv
    print('class', cls, 'all 161 PUA advance>0, sum', total)
# width assert: sum of lookup advances == atlas advance sum for a word
out = transform('سلام')
for cls, key in [(15, 'menu'), (1, 'serif')]:
    s_lookup = sum(lookup_full(ord(c), cls)[0] for c in out)
    by_pua = {it['pua']: it['adv'] for it in atlas[key]}
    s_atlas = sum(by_pua[ord(c) - 0xE000] for c in out)
    assert s_lookup == s_atlas, (cls, s_lookup, s_atlas)
    print('width assert class', cls, 'سلام advance sum', s_lookup)
# menu ASCII + copyright custom, serif ASCII passthrough, unknown safe
adv, layer, count = lookup_full(ord('A'), 15); assert adv > 0 and count == 1
adv, layer, count = lookup_full(169, 15); assert adv > 0 and count == 1
assert lookup_full(ord('A'), 1)[0] == -1
assert lookup_full(0x4E2D, 1)[0] == -1
print('menu ASCII/copyright custom OK, serif ASCII passthrough OK')
# lookup_entry asm ABI exactly like original draw caller:
# rsi=&count, rdx=layers adjacent (count at rbp-0x54, layers rbp-0x50),
# ecx=class, r8d=page. Regression test for the swapped-pointer crash
# (fault in quad draw 0x1a53bd, backtrace 0x1a93dd on console).
FRAME = STACK + 0x6200
for cls, page, typ in [(1, 1, 0), (15, 0, 4)]:
    uc.mem_write(FRAME, struct.pack('<i', -99) + b'\xee' * 16 + b'\x5a' * 16)
    adv = call(uc, E['lookup_entry'], 0xE008, FRAME, FRAME + 4, cls, page)
    cnt, = struct.unpack('<i', bytes(uc.mem_read(FRAME, 4)))
    layer = struct.unpack('<4i', bytes(uc.mem_read(FRAME + 4, 16)))
    canary = bytes(uc.mem_read(FRAME + 20, 16))
    assert cnt == 1, (cls, cnt)
    assert adv > 0 and layer[3] == typ and 0 <= layer[0] < 600, (cls, adv, layer)
    assert canary == b'\x5a' * 16, 'write past layers!'
    print('lookup_entry draw-frame ABI class', cls, 'adv', adv, 'layer', layer)
# measure-style: count_ptr NULL must not crash or write through NULL
uc.mem_write(FRAME, b'\xee' * 16 + b'\x5a' * 16)
adv = call(uc, E['lookup_entry'], 0xE008, 0, FRAME, 1, 1)
layer = struct.unpack('<4i', bytes(uc.mem_read(FRAME, 16)))
assert adv > 0 and layer[3] == 0 and bytes(uc.mem_read(FRAME + 16, 16)) == b'\x5a' * 16
print('lookup_entry measure NULL-count OK adv', adv, 'layer', layer)
# PUA punctuation translation used by entry fallback to original lookup
for pua, want in [(0xE0A1, ','), (0xE0A3, '?')]:
    got = call(uc, E['hook_lookup_cp'], pua, 1) & 0xffffffff
    assert got == ord(want), (hex(pua), got)
print('PUA punctuation fallback translation OK')

# NULL guard both entries, all variants
for variant in LAY:
    e = LAY[variant]['entries']; u = fresh(variant)
    for name in ('blob_start', 'width_entry'):
        assert call(u, e[name], 0, 2, 0, 0) == 0, (variant, name)
    print(variant, 'NULL guard OK')
print('UNICORN V7 ALL OK (PH0=X PH1=R stack=RW)')
