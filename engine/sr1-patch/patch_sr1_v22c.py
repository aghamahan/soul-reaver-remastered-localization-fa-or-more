#!/usr/bin/env python3
"""v22c diagnostic on v22b: ASCII lookup forced to atlas page 0.

Round 30 byte proof: hook_lookup_full ASCII branch is menu-only
(menu = font_class==15; at 0x1ab492 cmp r8d,15 / jne 0x1ab4e4 skips
MENU_ASCII_AQ for class 1), and the v22 stub already returns -1 for
class 15, so that branch is dead in v22b. Class-1 English settings
already reach the original lookup; the remaining variable is the
atlas page (r8d) preserved by lookup_entry for non-PUA. Page 1
geometry entries 159..291 are the Persian quads on FONT2, page 0
ASCII geometry is original on FONT1. v22c forces page 0 only for
ASCII 32..126 and (c) 169 on the original-lookup path; PUA subtitle
forms keep their hook advance and are untouched, Cyrillic/Greek/CJK
keep their page. Minimal patch on the v22b ELF blob.
"""
import hashlib, pathlib, struct, subprocess, sys, zipfile

ENG = pathlib.Path(__file__).resolve().parent.parent
PATCH = ENG / 'patch'
def sha(b): return hashlib.sha256(b).hexdigest()
def rel32(src_next, dst): return struct.pack('<i', dst - src_next)

orig = (ENG / 'console/1/sr1.prx').read_bytes()
elf_b = bytearray((ENG / 'sr1-v22b-settings-orig-menu.prx').read_bytes())
assert sha(orig) == '7adab3d939998dfd86e0243bb20c4cc539d653e55bdab911ba65daa8cb0cb7a9'
assert sha(bytes(elf_b)) == '79fb5533de621adf246c525fa55e106085c750768e4d3d3e8237a99962b915df'
before = bytes(elf_b)

# Q1 byte proof anchors
assert elf_b[0x1ab492 + 0x4000:0x1ab492 + 0x4000 + 8].hex() == '4183f80f754c8d47'  # cmp r8d,15; jne +0x4c
assert elf_b[0x1ab41c + 0x4000:0x1ab41c + 0x4000 + 6].hex() == 'e97d09000090'      # jmp stub
assert elf_b[0x1abd9e + 0x4000:0x1abd9e + 0x4000 + 22].hex() == \
    '83fe0f740b8d870020ffffe974f6ffffb8ffffffffc3'
# lookup_entry negative path tail
assert elf_b[0x1abcf6 + 0x4000:0x1abcf6 + 0x4000 + 12].hex() == \
    '85c074034531c0e991000000'  # test eax,eax; je keep; xor r8d; jmp tramp
# free cave after v22 stub
STUB = 0x1abdb4
assert all(x == 0 for x in elf_b[STUB + 0x4000:STUB + 0x4000 + 64])

# stub: eax=isPUA, edi=cp (translated), r8d=page, rest restored
#   test eax,eax; jne page0
#   cmp edi,32; jb keep
#   cmp edi,126; jbe page0
#   cmp edi,169; jne keep
# page0: xor r8d,r8d
# keep: jmp tramp_lookup (0x1abd93)
stub = bytearray()
stub += bytes.fromhex('85c0') + b'\x75\x00'          # test eax,eax; jne page0 (patch)
stub += bytes.fromhex('83ff20') + b'\x72\x00'        # cmp edi,32; jb keep (patch)
stub += bytes.fromhex('83ff7e') + b'\x76\x00'        # cmp edi,126; jbe page0 (patch)
stub += bytes.fromhex('81ffa9000000') + b'\x75\x00'  # cmp edi,169; jne keep (patch)
page0 = STUB + len(stub)
stub += bytes.fromhex('4531c0')                      # xor r8d,r8d
keep = STUB + len(stub)
stub += b'\xe9' + rel32(keep + 5, 0x1abd93)          # jmp tramp_lookup
stub[3] = page0 - (STUB + 4)
stub[8] = keep - (STUB + 9)
stub[13] = page0 - (STUB + 14)
stub[21] = keep - (STUB + 22)
elf_b[STUB + 0x4000:STUB + 0x4000 + len(stub)] = stub
# hook the tail: jmp stub over test/je/xor first 5 bytes
site = 0x1abcf6
elf_b[site + 0x4000:site + 0x4000 + 5] = b'\xe9' + rel32(site + 5, STUB)

diff = [i - 0x4000 for i in range(len(elf_b)) if elf_b[i] != before[i]]
print('stub', hex(STUB), len(stub), 'bytes', bytes(stub).hex())
print('diff VAs', [hex(x) for x in diff])
assert all(site <= x < site + 5 or STUB <= x < STUB + len(stub) for x in diff)
# red line: serif geometry + menu geometry unchanged vs v22b
for base, n in [(0x1e1180, 292 * 28), (0x227450, 135 * 28)]:
    assert elf_b[base + 0x4000:base + 0x4000 + n] == before[base + 0x4000:base + 0x4000 + n]

elf = ENG / 'sr1-v22c-settings-orig-menu.prx'
elf.write_bytes(bytes(elf_b))
print(elf.name, len(elf_b), sha(bytes(elf_b)))
signed = ENG / 'sr1-v22c-settings-orig-menu-signed.prx'
subprocess.run([sys.executable, str(PATCH / 'make_fself.py'),
                str(elf), str(signed)], check=True,
               capture_output=True, text=True)
sb = signed.read_bytes()
assert sb[:4] == bytes.fromhex('4f153d1d')
print(signed.name, len(sb), sha(sb))

zin = zipfile.ZipFile(ENG / 'sr1-fa-dialogue-fa-tutorial-orig-menu-v22b.zip')
items = [(n, zin.read(n)) for n in zin.namelist()]; zin.close()
assert len(items) == 391
zp = ENG / 'sr1-fa-dialogue-fa-tutorial-orig-menu-v22c.zip'
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for n, d in items:
        z.writestr(n, sb if n == '1/sr1.prx' else d)
z = zipfile.ZipFile(zp)
assert z.testzip() is None and len(z.namelist()) == 391
changed = [n for n, d in items if z.read(n) != d]
assert changed == ['1/sr1.prx'], changed
for n, d in items:
    if n != '1/sr1.prx':
        assert sha(z.read(n)) == sha(d), n
print(zp.name, zp.stat().st_size, sha(zp.read_bytes()),
      'entries 391 testzip OK changed vs v22b:', changed)
