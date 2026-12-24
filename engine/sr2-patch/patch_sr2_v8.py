#!/usr/bin/env python3
"""SR2 v8: readable English menu/settings in one version.

Evidence (no guessing):
- Console photos: menu/settings glyphs are slices. Offline render with
  menu geometry (0x66cfe0) + SR1 FONT0 HD atlas reproduces the photo
  glyph-for-glyph (OPTIONS/NEW GAME/LOAD GAME/RESUME); serif geometry
  page0 + FONT1 renders readable English; menu geometry + OG atlas
  renders readable gothic. So the menu path is class 15 (texture 15 =
  FONT0 HD left on console from v1 overlay) with menu geometry whose
  UV layout does not match that HD atlas.
- Class selection in all four text functions: class 15 only when host
  callback returns 1 AND flag bit 0x40 set; otherwise class 1.
  Sites: draw 0x581699 mov r13d,15; measure 0x580fc5 mov r15d,15;
  layout 0x581fa3 mov ecx,15; draw2/wrap 0x581add mov ecx,15.
- Fix: change those four immediates 15 -> 1. Menu/settings then use
  serif geometry page0 + FONT1 (already in zip, original SR1) with
  ASCII page0 lookup (existing hook). Measure/layout/draw/draw2 stay
  consistent. Persian subtitle/tutorial already class 1 (flag 0x40
  clear) and are untouched; crash fix v7 untouched.
Only 2/sr2.prx changes vs v7; 1/ byte-identical.
"""
import hashlib, pathlib, struct, subprocess, sys, zipfile
ROOT = pathlib.Path(__file__).resolve().parents[3]
ENG = ROOT / 'sr2/engine'
SITES = [0x581699, 0x580fc5, 0x581fa3, 0x581add]
def sha(b): return hashlib.sha256(b).hexdigest()

data = bytearray((ENG / 'sr2-v7.prx').read_bytes())
orig = bytes(data)
for va in SITES:
    off = va + 0x4000
    # mov r13d/r15d,15 = 41 bd/bf 0f000000 ; mov ecx,15 = b9 0f000000
    assert data[off:off+6].hex() in ('41bd0f000000', '41bf0f000000',
                                     'b90f000000f6', 'b90f00000075'), (hex(va), data[off:off+6].hex())
    imm = off + (2 if data[off] == 0x41 else 1)
    assert data[imm] == 15
    data[imm] = 1
diff = [i for i in range(len(data)) if data[i] != orig[i]]
assert len(diff) == 4, diff
print('ELF diff bytes:', [hex(i - 0x4000) for i in diff])
(ENG / 'sr2-v8.prx').write_bytes(bytes(data))
print('sr2-v8.prx', len(data), sha(bytes(data)))
subprocess.run([sys.executable, str(ROOT / 'sr1/engine/patch/make_fself.py'),
                str(ENG / 'sr2-v8.prx'), str(ENG / 'sr2-v8-signed.prx')],
               check=True, capture_output=True, text=True)
signed = (ENG / 'sr2-v8-signed.prx').read_bytes()
assert signed[:4] == bytes.fromhex('4f153d1d')
print('sr2-v8-signed.prx', len(signed), sha(signed))

src = zipfile.ZipFile(ROOT / 'sr1-sr2-fa-combined-v7.zip')
zp = ROOT / 'sr1-sr2-fa-combined-v8.zip'
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for info in src.infolist():
        z.writestr(info.filename, signed if info.filename == '2/sr2.prx'
                   else src.read(info.filename))
z = zipfile.ZipFile(zp)
assert z.testzip() is None
assert z.namelist() == src.namelist()
changed = [n for n in z.namelist() if z.read(n) != src.read(n)]
assert changed == ['2/sr2.prx'], changed
assert all(src.read(n) == z.read(n) for n in src.namelist()
           if n.startswith('1/'))
print(zp.name, len(z.namelist()), sha(zp.read_bytes()),
      'testzip OK, only 2/sr2.prx changed, 1/ identical')
