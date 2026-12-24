#!/usr/bin/env python3
"""v22b: complete the four-part original-menu definition.

v22 already had (verified on bytes):
 1. menu geometry entries 0..134 at 0x227450 == original
 2. lookup hook class 15 -> stub at 0x1abd9e returns -1 (original lookup)
 3. FONT0/FONT0_OG original, FONT1 original, FONT2 Persian
Missing:
 4. layout/draw2 class immediates still forced to 1; restore to 15.
Minimal patch on the existing v22 ELF blob: two immediate bytes.
Subtitle/tutorial flag 2 has no 0x40 bit, so class stays 1 there.
"""
import hashlib, pathlib, subprocess, sys, zipfile

ENG = pathlib.Path(__file__).resolve().parent.parent
PATCH = ENG / 'patch'
def sha(b): return hashlib.sha256(b).hexdigest()

orig = (ENG / 'console/1/sr1.prx').read_bytes()
v22 = bytearray((ENG / 'sr1-v22-settings-orig-menu.prx').read_bytes())
assert sha(orig) == '7adab3d939998dfd86e0243bb20c4cc539d653e55bdab911ba65daa8cb0cb7a9'
assert sha(bytes(v22)) == '1b6380e3041b6b5c558c607e4159b725d6be075863eb182e488d817a2dead501'

# component 1: menu geometry 0..134 original
base = 0x227450 + 0x4000
assert v22[base:base + 135 * 28] == orig[base:base + 135 * 28]
# component 2: lookup stub
assert v22[0x1ab41c + 0x4000:0x1ab41c + 0x4000 + 6].hex() == 'e97d09000090'
assert v22[0x1abd9e + 0x4000:0x1abd9e + 0x4000 + 22].hex() == \
    '83fe0f740b8d87' + '0020ffff' + 'e9' + '74f6ffff' + 'b8ffffffffc3'
# component 4: restore immediates 1 -> 15 (layout, draw2)
for va in (0x1a9b53, 0x1a968d):
    off = va + 0x4000
    assert orig[off:off + 5].hex() == 'b90f000000', hex(va)
    assert v22[off:off + 5].hex() == 'b901000000', hex(va)
    v22[off + 1] = 0x0f
    assert v22[off:off + 5] == orig[off:off + 5]
# draw/measure immediates already original 15
for va, pat in [(0x1a9249, '41bd0f000000'), (0x1a8b75, '41bf0f000000')]:
    off = va + 0x4000
    assert v22[off:off + 6].hex() == pat == orig[off:off + 6].hex()
# red line: serif geometry == v15 patched (subtitle), unchanged here
v15 = (ENG / 'sr1-v15-settings-menu-og.prx').read_bytes()
sbase = 0x1e1180 + 0x4000
assert v22[sbase:sbase + 292 * 28] == v15[sbase:sbase + 292 * 28]
v22_before = (ENG / 'sr1-v22-settings-orig-menu.prx').read_bytes()
diff = [i for i in range(len(v22)) if v22[i] != v22_before[i]]
assert diff == sorted([0x1a9b54 + 0x4000, 0x1a968e + 0x4000]), diff

elf = ENG / 'sr1-v22b-settings-orig-menu.prx'
elf.write_bytes(bytes(v22))
print(elf.name, len(v22), sha(bytes(v22)), 'diff vs v22 ELF: 2 bytes')

signed = ENG / 'sr1-v22b-settings-orig-menu-signed.prx'
subprocess.run([sys.executable, str(PATCH / 'make_fself.py'),
                str(elf), str(signed)], check=True,
               capture_output=True, text=True)
sb = signed.read_bytes()
assert sb[:4] == bytes.fromhex('4f153d1d')
print(signed.name, len(sb), sha(sb))

zin = zipfile.ZipFile(ENG / 'sr1-fa-dialogue-fa-tutorial-orig-menu-v22.zip')
items = [(n, zin.read(n)) for n in zin.namelist()]; zin.close()
assert len(items) == 391
# component 3: fonts original/Persian as in v22
assert sha(dict(items)['1/TEX/FONT0.DDS']) == \
    'e6860b37e5022589659253d120c7fb0f25067887e24eecb48ddcda8cd43f513f'
assert sha(dict(items)['1/TEX/FONT0_OG.DDS']) == \
    '6cf7802f24df41d46c096114d171072064f3e3d9075d060f6c49822309909e95'
zp = ENG / 'sr1-fa-dialogue-fa-tutorial-orig-menu-v22b.zip'
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for n, d in items:
        z.writestr(n, sb if n == '1/sr1.prx' else d)
z = zipfile.ZipFile(zp)
assert z.testzip() is None and len(z.namelist()) == 391
changed = [n for n, d in items if z.read(n) != d]
assert changed == ['1/sr1.prx'], changed
print(zp.name, zp.stat().st_size, sha(zp.read_bytes()),
      'entries 391 testzip OK changed vs v22:', changed)
