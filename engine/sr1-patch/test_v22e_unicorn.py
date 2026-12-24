#!/usr/bin/env python3
"""Offline Unicorn test v8 center-fix: PH0=X, PH1=R, stack=RW.

tramp_layout (original layout) is intercepted at its cave address:
args are recorded and it returns 1, so fa_layout/layout_entry logic
(wrap, visual order, y steps, passthrough) is tested exactly without
the game's vtable globals. Centering itself is the original layout's
x+(512-linewidth)/2 on the exact PUA width, asserted from recorded
visual strings + lookup advances.
"""
import json, pathlib, struct
from unicorn import (Uc, UC_ARCH_X86, UC_MODE_64, UC_PROT_EXEC,
                     UC_PROT_READ, UC_PROT_WRITE, UC_HOOK_CODE)
from unicorn.x86_const import (UC_X86_REG_RSP, UC_X86_REG_RDI, UC_X86_REG_RSI,
    UC_X86_REG_RDX, UC_X86_REG_RCX, UC_X86_REG_R8, UC_X86_REG_RAX,
    UC_X86_REG_RIP, UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2,
    UC_X86_REG_XMM3)
ENG = pathlib.Path(__file__).resolve().parent.parent
LAY = json.loads((ENG / 'patch/v15_layout.json').read_text())
E = LAY['v15-settings-menu-og']['entries']
STACK, SENT, IN, BUF = 0x70000000, 0x60000000, 0x70008000, 0x70009000

d = (ENG / 'sr1-v22e-fixed-buttons.prx').read_bytes()
uc = Uc(UC_ARCH_X86, UC_MODE_64)
uc.mem_map(0, 0x1ac000, UC_PROT_EXEC)
uc.mem_write(0, d[0x4000:0x4000 + 0x1ac000])
uc.mem_map(0x1ac000, 0x80000, UC_PROT_READ)
uc.mem_write(0x1ac000, d[0x1b0000:0x1b0000 + 0x80000])
uc.mem_map(STACK, 0x10000, UC_PROT_READ | UC_PROT_WRITE)
uc.mem_map(SENT, 0x1000, UC_PROT_EXEC)

tramp_calls = []
def on_tramp(uc, address, size, data):
    rsp = uc.reg_read(UC_X86_REG_RSP)
    ret, = struct.unpack('<Q', bytes(uc.mem_read(rsp, 8)))
    rdi = uc.reg_read(UC_X86_REG_RDI)
    s = b''
    if rdi:
        s = bytes(uc.mem_read(rdi, 1024)).split(b'\0')[0]
    def f(reg):
        return struct.unpack('<f', struct.pack('<Q', uc.reg_read(reg))[:4])[0]
    tramp_calls.append(dict(s=s.decode('utf-8', 'replace'),
        flag=uc.reg_read(UC_X86_REG_RSI) & 0xffffffff,
        color=uc.reg_read(UC_X86_REG_RDX) & 0xffffffff,
        x=f(UC_X86_REG_XMM0), y=f(UC_X86_REG_XMM1),
        scale=f(UC_X86_REG_XMM2), maxw=f(UC_X86_REG_XMM3)))
    uc.reg_write(UC_X86_REG_RAX, 1)
    uc.reg_write(UC_X86_REG_RSP, rsp + 8)
    uc.reg_write(UC_X86_REG_RIP, ret)
uc.hook_add(UC_HOOK_CODE, on_tramp, begin=E['tramp_layout'],
            end=E['tramp_layout'])
TRAMP_DRAW = E['tramp_layout'] + 11
uc.hook_add(UC_HOOK_CODE, on_tramp, begin=TRAMP_DRAW, end=TRAMP_DRAW)

def call(addr, rdi=0, rsi=0, rdx=0, rcx=0, r8=0, xmm=(0, 0, 0, 0)):
    rsp = STACK + 0x7000
    uc.mem_write(rsp, struct.pack('<Q', SENT))
    for reg, val in [(UC_X86_REG_RSP, rsp), (UC_X86_REG_RDI, rdi),
                     (UC_X86_REG_RSI, rsi), (UC_X86_REG_RDX, rdx),
                     (UC_X86_REG_RCX, rcx), (UC_X86_REG_R8, r8)]:
        uc.reg_write(reg, val)
    for reg, val in zip([UC_X86_REG_XMM0, UC_X86_REG_XMM1,
                         UC_X86_REG_XMM2, UC_X86_REG_XMM3], xmm):
        uc.reg_write(reg, struct.unpack('<Q', struct.pack('<fI', val, 0))[0])
    uc.emu_start(addr, SENT, count=2000000)
    assert uc.reg_read(UC_X86_REG_RSP) == rsp + 8, 'rsp not restored'
    rax = uc.reg_read(UC_X86_REG_RAX) & 0xffffffff
    return rax - 2**32 if rax >= 2**31 else rax

def put(s):
    uc.mem_write(IN, s.encode() + b'\0'); return IN

LAYERS, COUNT = STACK + 0x6000, STACK + 0x6100
def lookup(cp, cls):
    uc.mem_write(LAYERS, b'\xee' * 16); uc.mem_write(COUNT, struct.pack('<i', -7))
    adv = call(E['hook_lookup_full'], cp, cls, LAYERS, COUNT)
    layer = struct.unpack('<4i', bytes(uc.mem_read(LAYERS, 16)))
    count, = struct.unpack('<i', bytes(uc.mem_read(COUNT, 4)))
    return adv, layer, count

# logical Persian advances (layout measuring original string)
for cp, cls, want in [(0x633, 1, 19), (0x644, 1, 10), (0x627, 1, 6),
                      (0x645, 1, 12)]:
    adv, layer, count = lookup(cp, cls)
    assert adv == want and count == 1, (hex(cp), cls, adv, layer, count)
    assert layer[3] == 0
adv, layer, count = lookup(0x60C, 1); assert (adv, count) == (4, 0)
adv, layer, count = lookup(0x200C, 1); assert (adv, count) == (0, 0)
assert lookup(ord('A'), 1)[0] == -1
print('logical Persian/punct/ZWNJ lookup advances OK')

# v22 prediction: menu class15 lookup fully original (-1)
for cp in [ord('S'),ord('e'),ord('t'),0x633,0xE000,0xE050]:
    assert lookup(cp,15)[0]==-1,(hex(cp),lookup(cp,15))
print('v22 menu lookup passthrough OK')
# PUA regression: serif forms advance>0
for cls in (1,):
    for pua in range(0xE000, 0xE000 + 161):
        adv, layer, count = lookup(pua, cls)
        assert adv > 0 and count in (0, 1), (hex(pua), cls, adv)
print('PUA advances regression OK')

def visual_width(s, cls=1):
    return sum(lookup(ord(c), cls)[0] if ord(c) >= 0xE000 else
               {32: 6, 44: 4, 46: 4}.get(ord(c), 8) for c in s)

# centered subtitle from Mahan photo: one line, exact center
tramp_calls.clear()
line = 'اما این توان‌فرساست، ابتدا باید نیرویت کاملاً بازگردد.'
n = call(E['fa_layout'], put(line), 2, 0x1234, xmm=(0, 100, 0.58, 460))
assert n == 1 and len(tramp_calls) == 1, (n, tramp_calls)
c = tramp_calls[0]
assert c['flag'] == 2 and c['color'] == 0x1234 and c['x'] == 0
assert abs(c['y'] - 100) < 0.01 and abs(c['scale'] - 0.58) < 0.001
assert c['maxw'] == 4096
w = visual_width(c['s']) * 0.58
print('photo line visual width', round(w, 1),
      'centered start', round((512 - w) / 2, 1), 'end', round((512 + w) / 2, 1))
assert 0 < (512 - w) / 2 and (512 + w) / 2 < 512
assert any(0xE000 <= ord(ch) < 0xE200 for ch in c['s'])

# wrap: long logical line, lines stay in logical order, y steps 20*scale
tramp_calls.clear()
long_line = ' '.join(['خدای کهن'] * 12)
n = call(E['fa_layout'], put(long_line), 2, 0, xmm=(0, 50, 0.58, 200))
assert n >= 2 and len(tramp_calls) == n, (n, tramp_calls)
for i, c in enumerate(tramp_calls):
    assert abs(c['y'] - (50 + i * 20 * 0.58)) < 0.01, c
    assert visual_width(c['s']) * 0.58 <= 200.5, (i, visual_width(c['s']))
print('wrap OK lines', n, 'widths',
      [round(visual_width(c['s']) * 0.58, 1) for c in tramp_calls])

# explicit newline + vertical-center flag bit2
tramp_calls.clear()
n = call(E['fa_layout'], put('سلام\nخدای کهن'), 2 | 4, 0,
         xmm=(0, 100, 0.5, 460))
assert n == 2 and len(tramp_calls) == 2
assert abs(tramp_calls[0]['y'] - 105) < 0.01, tramp_calls
assert abs(tramp_calls[1]['y'] - 115) < 0.01, tramp_calls
print('newline + vertical flag OK', [c['y'] for c in tramp_calls])

# passthrough decisions inside fa_layout
tramp_calls.clear()
assert call(E['fa_layout'], put('سلام'), 0, 0, xmm=(0, 0, 0.58, 460)) == -1
assert call(E['fa_layout'], put('Hello'), 2, 0, xmm=(0, 0, 0.58, 460)) == -1
assert not tramp_calls
print('fa_layout passthrough decisions OK')

# layout_entry: handled centered Persian
tramp_calls.clear()
n = call(E['layout_entry'], put('به یاری آن‌ها می‌توانی ماده گرد آوری'),
         2, 0x77, xmm=(0, 90, 0.58, 460))
assert n == 1 and len(tramp_calls) == 1 and tramp_calls[0]['color'] == 0x77
w = visual_width(tramp_calls[0]['s']) * 0.58
print('layout_entry handled, width', round(w, 1),
      'start', round((512 - w) / 2, 1))

# layout_entry: passthrough args restored exactly (English + non-center)
for s, flag in [('Hello world', 2), ('سلام', 0x20)]:
    tramp_calls.clear()
    n = call(E['layout_entry'], put(s), flag, 0x55, xmm=(10, 20, 0.5, 300))
    assert n == 1 and len(tramp_calls) == 1, (s, n, tramp_calls)
    c = tramp_calls[0]
    assert c['s'] == s and c['flag'] == flag and c['color'] == 0x55, c
    assert (c['x'], c['y'], c['maxw']) == (10, 20, 300), c
    assert abs(c['scale'] - 0.5) < 0.001
print('layout_entry passthrough args exact OK')

# layout_entry NULL -> original (intercepted tramp) with rdi=0
tramp_calls.clear()
n = call(E['layout_entry'], 0, 2, 0, xmm=(0, 0, 0.58, 460))
assert len(tramp_calls) == 1 and tramp_calls[0]['s'] == ''
print('layout_entry NULL passthrough OK')

# v11 crash + v14 HD-flag regression: Persian draw flag 0 scale>=0.45
# must reach original draw with PUA string, flag 0x42, x=0,
# scale*1.25. v11 clobbered rax (string ptr) with 0x3fa00000 (1.25f).
tramp_calls.clear()
call(E['blob_start'], put('تنظیمات'), 0, 0x99, rcx=0x200, xmm=(15, 40, 0.75, 0))
assert len(tramp_calls) == 1, tramp_calls
c = tramp_calls[0]
assert c['flag'] == 0x42 and c['x'] == 0 and abs(c['scale'] - 0.9375) < 0.001, c
assert any(0xE000 <= ord(ch) < 0xE200 for ch in c['s']), c
print('settings draw center+HD flag regression OK', c)
# small Persian hint unchanged; English unchanged
for s_in, flag, scale in [('سلام', 0, 0.3), ('Settings', 0, 0.75)]:
    tramp_calls.clear()
    call(E['blob_start'], put(s_in), flag, 0x99, xmm=(15, 40, scale, 0))
    c = tramp_calls[0]
    assert c['flag'] == 0 and c['x'] == 15 and abs(c['scale'] - scale) < 0.001, c
print('draw passthrough small/English OK')
# v15: press/tutorial (ecx=0) must NOT get HD flag 0x42
tramp_calls.clear()
call(E['blob_start'], put('فشار دهید'), 0, 0x99, rcx=0, xmm=(15, 40, 0.75, 0))
c = tramp_calls[0]
assert c['flag'] == 2 and c['x'] == 0, c
print('press/tutorial no-HD regression OK', c)

# draw/measure NULL guards regression
assert call(E['blob_start'], 0, 2) == 0
assert call(E['width_entry'], 0, 2) == 0

# v22b extra: class immediates restored to original 15 in layout/draw2,
# draw/measure already 15; subtitle flag 2 has no 0x40 so class stays 1
for va in (0x1a9b53, 0x1a968d):
    assert d[va+0x4000:va+0x4000+5].hex() == 'b90f000000', hex(va)
print('v22b layout/draw2 immediates = 15 original OK')
# menu English: lookup class15 passthrough for full ASCII range
for cp in range(32, 127):
    assert lookup(cp, 15)[0] == -1, cp
print('menu English ASCII lookup class15 passthrough OK')
# mixed Persian + digits + placeholder layout flag 2
tramp_calls.clear()
n = call(E['layout_entry'], put('نیرو 123 @ACT5 کامل شد'), 2, 0x11,
         xmm=(0, 90, 0.58, 460))
assert n >= 1 and tramp_calls, (n, tramp_calls)
assert any('123' in c['s'] or '@ACT5' in c['s'] for c in tramp_calls), tramp_calls
print('mixed digit/placeholder subtitle OK', [c['s'] for c in tramp_calls])
# tutorial Persian flag 2 via layout
tramp_calls.clear()
n = call(E['layout_entry'], put('نگه داشتن برای پرواز'), 2, 0x22,
         xmm=(0, 90, 0.58, 460))
assert n == 1 and tramp_calls[0]['flag'] == 2, tramp_calls
print('tutorial Persian flag2 OK')
# Confirm/Back English draw passthrough flag 0x80
for s_in in ('Confirm', 'Back'):
    tramp_calls.clear()
    call(E['blob_start'], put(s_in), 0x80, 0x99, xmm=(15, 40, 0.5, 0))
    c = tramp_calls[0]
    assert c['s'] == s_in and c['flag'] == 0x80, c
print('Confirm/Back English passthrough OK')


# v22c: lookup_entry original-lookup path page forcing.
# Intercept tramp_lookup (0x1abd93): record args, return advance 7.
tramp_lookup_calls = []
def on_tramp_lookup(uc, address, size, data):
    rsp = uc.reg_read(UC_X86_REG_RSP)
    ret, = struct.unpack('<Q', bytes(uc.mem_read(rsp, 8)))
    tramp_lookup_calls.append(dict(
        cp=uc.reg_read(UC_X86_REG_RDI) & 0xffffffff,
        count_ptr=uc.reg_read(UC_X86_REG_RSI),
        layers=uc.reg_read(UC_X86_REG_RDX),
        cls=uc.reg_read(UC_X86_REG_RCX) & 0xffffffff,
        page=uc.reg_read(UC_X86_REG_R8) & 0xffffffff))
    uc.reg_write(UC_X86_REG_RAX, 7)
    uc.reg_write(UC_X86_REG_RSP, rsp + 8)
    uc.reg_write(UC_X86_REG_RIP, ret)
uc.hook_add(UC_HOOK_CODE, on_tramp_lookup, begin=0x1abd93, end=0x1abd93)
def lookup_entry(cp, cls, page):
    tramp_lookup_calls.clear()
    adv = call(E['lookup_entry'], cp, COUNT, LAYERS, cls, page)
    return adv, list(tramp_lookup_calls)
# settings ASCII class1 page1 -> original lookup page0 (FONT1)
for cp in [ord('S'), ord('e'), 32, 126, 169]:
    adv, calls = lookup_entry(cp, 1, 1)
    assert adv == 7 and len(calls) == 1, (cp, adv, calls)
    assert calls[0]['cp'] == cp and calls[0]['cls'] == 1 and calls[0]['page'] == 0, calls
print('v22c settings ASCII class1 -> original lookup page0 OK')
# menu ASCII class15 page1 -> original lookup page0 (FONT0)
adv, calls = lookup_entry(ord('S'), 15, 1)
assert calls[0]['cls'] == 15 and calls[0]['page'] == 0, calls
# Cyrillic keeps page (not ASCII)
adv, calls = lookup_entry(0x430, 1, 1)
assert calls[0]['cp'] == 0x430 and calls[0]['page'] == 1, calls
print('v22c menu ASCII page0 + Cyrillic page preserved OK')
# PUA subtitle form: hook advance, never reaches original lookup
adv, calls = lookup_entry(0xE000, 1, 1)
assert adv > 0 and not calls, (adv, calls)
# PUA punctuation: translated, original lookup page0
adv, calls = lookup_entry(0xE0A1, 1, 1)
assert len(calls) == 1 and calls[0]['page'] == 0, calls
print('v22c PUA subtitle untouched OK', hex(0xE0A1), calls)

print('UNICORN V22E ALL OK (PH0=X PH1=R stack=RW)')

# v22e: private button cps E200..E220 -> button cp page1 via lookup hook site
def lookup_site(cp, cls, page):
    tramp_lookup_calls.clear()
    adv = call(0x1aa560, cp, COUNT, LAYERS, cls, page)
    return adv, list(tramp_lookup_calls)
BUTTONS=[32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,50,49,48,224,225,226,227,228,229,230,232,233,234,235,236,237,238]
for i,bc in enumerate(BUTTONS):
    adv,calls=lookup_site(0xE200+i,1,0)
    assert len(calls)==1 and calls[0]['cp']==bc and calls[0]['page']==1,(i,bc,calls)
print('v22e all 33 private button cps -> icon cp page1 OK')
# literal punctuation/space/digits page1 -> page0 (literal glyph)
for cp in [32,33,36,44,46,48,49,50,58,63]:
    adv,calls=lookup_site(cp,1,1)
    assert len(calls)==1 and calls[0]['cp']==cp and calls[0]['page']==0,(cp,calls)
print('v22e literal ! $ , . space digits page0 OK')
# mixed sentence per-char: "Press !, go." literal; token cp E201 icon
seq=[(ord(c),0) for c in 'Press !, go.']+[(0xE201,1)]
pages=[lookup_site(cp,1,1)[1][0]['page'] for cp,_ in seq]
assert pages[-1]==1 and all(p==0 for p in pages[:-1]),pages
print('v22e mixed literal sentence + icon OK',pages)
# reader 0x1a8d20: map PH7 table + host global, apply name relocs
import struct as _st
uc.mem_map(0x230000,0x20000,UC_PROT_READ|UC_PROT_WRITE)
uc.mem_write(0x230000,d[0x234000:0x234000+0x20000])
# name ptr relocs: addends from RELA (type8) for table entries
rela_off=0x24b910+(0x5e50650-0x5e4f910)
for i in range(0x136b0//24):
    r_off,r_info,r_add=_st.unpack_from('<QQq',d,rela_off+i*24)
    if 0x2440a0<=r_off<0x2445c8:
        uc.mem_write(r_off,_st.pack('<Q',r_add))
HOST=0x50000000
uc.mem_map(HOST,0x10000,UC_PROT_READ|UC_PROT_WRITE)
uc.mem_write(HOST+0xbd4,_st.pack('<i',1))  # platform column 1
uc.mem_map(0x36b0000,0x10000,UC_PROT_READ|UC_PROT_WRITE)
uc.mem_write(0x36bbb48,_st.pack('<Q',HOST))

# intercept libc strchr/strlen/strncmp thunks for reader test
def _cstr(addr):
    return bytes(uc.mem_read(addr,256)).split(b'\0')[0]
def _ret(val):
    rsp=uc.reg_read(UC_X86_REG_RSP)
    ret,=_st.unpack('<Q',bytes(uc.mem_read(rsp,8)))
    uc.reg_write(UC_X86_REG_RAX,val); uc.reg_write(UC_X86_REG_RSP,rsp+8); uc.reg_write(UC_X86_REG_RIP,ret)
def _strchr(uc,a,sz,d):
    s=_cstr(uc.reg_read(UC_X86_REG_RDI)); ch=uc.reg_read(UC_X86_REG_RSI)&0xff
    i=s.find(bytes([ch])); _ret(uc.reg_read(UC_X86_REG_RDI)+i if i>=0 else 0)
def _strlen(uc,a,sz,d): _ret(len(_cstr(uc.reg_read(UC_X86_REG_RDI))))
def _strncmp(uc,a,sz,d):
    n=uc.reg_read(UC_X86_REG_RDX)
    x=bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RDI),n)); y=bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RSI),n))
    _ret(0 if x==y else (1 if x>y else 0xffffffff))
uc.hook_add(UC_HOOK_CODE,_strchr,begin=0x1aa970,end=0x1aa970)
uc.hook_add(UC_HOOK_CODE,_strlen,begin=0x1aa980,end=0x1aa980)
uc.hook_add(UC_HOOK_CODE,_strncmp,begin=0x1aaaf0,end=0x1aaaf0)
CPOUT,PAGEOUT=STACK+0x6200,STACK+0x6204
def read_token(s):
    uc.mem_write(CPOUT,_st.pack('<i',-99)); uc.mem_write(PAGEOUT,_st.pack('<i',-99))
    r=call(0x1a8d20,CPOUT,put(s),PAGEOUT)
    cp,=_st.unpack('<i',bytes(uc.mem_read(CPOUT,4)))
    pg,=_st.unpack('<i',bytes(uc.mem_read(PAGEOUT,4)))
    return r,cp,pg
for s,want in [('<joy-a>',0xE201),('<joy-y>',0xE204),('<joy-home>',0xE200),('<joyrs-left>',0xE220)]:
    r,cp,pg=read_token(s)
    assert cp==want and pg==1,(s,r,hex(cp),pg)
print('v22e reader token -> private cp page1 OK')
# tutorial with button + Confirm/Back with icon: draw passthrough keeps token text
for s_in in ('<joy-a> Confirm','<joy-b> Back'):
    tramp_calls.clear()
    call(E['blob_start'],put(s_in),0x80,0x99,xmm=(15,40,0.5,0))
    assert tramp_calls[0]['s']==s_in,tramp_calls
print('v22e Confirm/Back with icon draw passthrough OK')
print('UNICORN V22E BUTTONS ALL OK')

# v22e static XO check: PH0 flags=1 (X only). No data read from PH0
# in either v22e stub: no rip-relative, memory operands only stack
# [rbp] reads / [r14] out-write; lea is address math, never reads.
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
_md = Cs(CS_ARCH_X86, CS_MODE_64)
for _va, _n in [(0x1abdd2, 76), (0x1abe21, 47)]:
    for _ins in _md.disasm(d[_va+0x4000:_va+0x4000+_n], _va):
        assert 'rip' not in _ins.op_str, _ins
        if '[' in _ins.op_str and _ins.mnemonic != 'lea':
            assert 'rbp' in _ins.op_str or _ins.op_str.startswith('dword ptr [r14]'), _ins
# old table bytes gone: stub slot tail is nop padding, not button table
assert d[0x1abdd2+76+0x4000:0x1abdd2+79+0x4000] == b'\x90\x90\x90'
print('v22e static XO check OK: no data read from PH0 in stubs')
