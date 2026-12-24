#!/usr/bin/env python3
"""v22d on v22c: button tokens via private codepoints, literals intact.

Console v22c: settings+menu+subtitle OK, buttons literal
(CIRCLE->33 '!', SQUARE->36 '$'): button token = ASCII cp + page 1,
v22c forced ASCII 32..126 to page 0.

Audit (386 text files in v22c zip, tokens stripped): literal use of
button codepoints is common -- space 32295, '.' 3081, ',' 2002,
'!' 144, "'" 501, '(' 193, digits 0/1/2 thousands. A blanket
codepoint exemption in lookup would turn literal space/./,/! in
page-1 text into button icons. Rejected.

Correct path: distinguish at token decode, the only place token vs
literal is known.
- Token table 0x2440a0: 33 entries x 40B; +0..+20 six i32 platform
  codepoints, +24 name ptr (RELATIVE reloc), +32 cached name len.
  Reader 0x1a8d20: '<' check, lea r14,0x2440a0, loop rbx+=0x28 to
  0x528, name [rbx+r14+0x18], platform ecx=[host+0xbd4] (5->+0xbd8),
  cp=[rbx+r14+ecx*4], page=1 fixed (mov eax,1 @0x1a8e1e).
  PS5 column 1 (joy-a=33, joy-y=36 match console):
  [32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,50,49,48,
   224,225,226,227,228,229,230,232,233,234,235,236,237,238]
- Patch reader match tail @0x1a8e08 -> stub: cp := 0xE200+index
  (index=rbx/40), page stays 1. Literal chars never pass here.
- Redirect lookup hook @0x1aa560 -> stub: cp E200..E220 ->
  edi=button cp (byte table), r8d=1, jmp tramp_lookup 0x1abd93;
  else jmp lookup_entry 0x1abc8b (v22c path unchanged, incl. its
  ASCII page-0 stub @0x1abdb4).
- Cave 0x1abdd2..0x1ac000 (558 zero bytes PH0) holds both stubs.
"""
import hashlib, pathlib, struct, subprocess, sys, zipfile
from keystone import Ks, KS_ARCH_X86, KS_MODE_64

ENG = pathlib.Path(__file__).resolve().parent.parent
PATCH = ENG / 'patch'
def sha(b): return hashlib.sha256(b).hexdigest()
def rel32(src_next, dst): return struct.pack('<i', dst - src_next)

BUTTONS = [32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,50,49,48,
           224,225,226,227,228,229,230,232,233,234,235,236,237,238]
assert len(BUTTONS) == 33 and all(c < 256 for c in BUTTONS)

elf_b = bytearray((ENG / 'sr1-v22c-settings-orig-menu.prx').read_bytes())
assert sha(bytes(elf_b)) == 'bd7cdd85b8977f22aff8fded3f4fc8ca6868472b41fe9c390924a682f33147c0'
before = bytes(elf_b)
CAVE = 0x1abdd2
assert all(x == 0 for x in before[CAVE+0x4000:0x1ac000+0x4000])
# anchors: reader match tail, lookup hook jmp, v22c stub
assert before[0x1a8e08+0x4000:0x1a8e08+0x4000+8].hex() == '8b45cc4c8b65b849'
assert before[0x1aa560+0x4000:0x1aa560+0x4000+6].hex() == 'e92617000090'  # jmp lookup_entry
assert before[0x1abdb4+0x4000:0x1abdb4+0x4000+30].hex() == \
    '85c0751283ff20721083ff7e760881ffa900000075034531c0e9c1ffffff'

ks = Ks(KS_ARCH_X86, KS_MODE_64)
# lookup stub at CAVE
asm_lookup = """
    cmp edi, 0xE200
    jb orig
    cmp edi, 0xE220
    ja orig
    lea rax, [rip + arr]
    sub edi, 0xE200
    movzx edi, byte ptr [rax + rdi]
    mov r8d, 1
    jmp 0x1abd93
orig:
    jmp 0x1abc8b
arr:
"""
code, _ = ks.asm(asm_lookup, addr=CAVE)
lookup_stub = bytes(code) + bytes(BUTTONS)
READER_STUB = CAVE + len(lookup_stub)
# reader stub: rbx=entry offset, rbp frame; replicate tail with E200+idx
asm_reader = """
    xor ecx, ecx
    mov eax, ebx
divloop:
    cmp eax, 40
    jb done
    sub eax, 40
    inc ecx
    jmp divloop
done:
    add ecx, 0xE200
    mov r12, qword ptr [rbp - 0x48]
    mov r14, qword ptr [rbp - 0x50]
    mov rbx, qword ptr [rbp - 0x30]
    mov eax, 1
    mov dword ptr [r14], ecx
    jmp 0x1a9108
"""
code, _ = ks.asm(asm_reader, addr=READER_STUB)
reader_stub = bytes(code)
total = len(lookup_stub) + len(reader_stub)
assert total <= 558, total
elf_b[CAVE+0x4000:CAVE+0x4000+len(lookup_stub)] = lookup_stub
elf_b[READER_STUB+0x4000:READER_STUB+0x4000+len(reader_stub)] = reader_stub
# redirect lookup hook and reader tail
elf_b[0x1aa560+0x4000:0x1aa560+0x4000+5] = b'\xe9' + rel32(0x1aa565, CAVE)
elf_b[0x1a8e08+0x4000:0x1a8e08+0x4000+5] = b'\xe9' + rel32(0x1a8e0d, READER_STUB)

diff = [i-0x4000 for i in range(len(elf_b)) if elf_b[i] != before[i]]
print('lookup stub', hex(CAVE), len(lookup_stub), lookup_stub.hex())
print('reader stub', hex(READER_STUB), len(reader_stub), reader_stub.hex())
print('diff VAs', [hex(x) for x in diff if x < 0x1ab000],
      'cave', hex(CAVE), '..', hex(CAVE+total))
assert all(x in range(0x1aa560, 0x1aa565) or x in range(0x1a8e08, 0x1a8e0d)
           or CAVE <= x < CAVE+total for x in diff)
for base, n in [(0x1e1180, 292*28), (0x227450, 135*28)]:
    assert elf_b[base+0x4000:base+0x4000+n] == before[base+0x4000:base+0x4000+n]

elf = ENG / 'sr1-v22d-fixed-buttons.prx'
elf.write_bytes(bytes(elf_b))
print(elf.name, len(elf_b), sha(bytes(elf_b)))
signed = ENG / 'sr1-v22d-fixed-buttons-signed.prx'
subprocess.run([sys.executable, str(PATCH/'make_fself.py'), str(elf), str(signed)],
               check=True, capture_output=True, text=True)
sb = signed.read_bytes()
assert sb[:4] == bytes.fromhex('4f153d1d')
print(signed.name, len(sb), sha(sb))

zin = zipfile.ZipFile(ENG/'sr1-fa-dialogue-fa-tutorial-orig-menu-v22c.zip')
items = [(n, zin.read(n)) for n in zin.namelist()]; zin.close()
assert len(items) == 391
zp = ENG/'sr1-fa-dialogue-fa-tutorial-fixed-buttons-v22d.zip'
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
      'entries 391 testzip OK changed vs v22c:', changed)
