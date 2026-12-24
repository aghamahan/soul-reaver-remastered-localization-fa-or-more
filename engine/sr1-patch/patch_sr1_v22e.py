#!/usr/bin/env python3
"""v22e on v22d: fix SYSTEM_XO_VIOLATION at launch.

Console v22d: Game or App Error PPSA18152, 0xa0020328
(SYSTEM_XO_VIOLATION), thread eboot.bin, game does not launch.

Root cause on bytes: PH0 is flags=1 (X only, execute-only), VA
0..0x1ac000. v22d lookup stub @0x1abdd2 kept its 33-byte button
table inside that XO cave and read it as data:
  0x1abde2 lea rax,[rip+0x17]        ; -> table 0x1abe00 (PH0)
  0x1abdef movzx edi,byte [rax+rdi]  ; data read from XO segment
First button lookup faults. v22c had no data read from PH0 and
launched; the only new data read in v22d is this one.

Fix: no table. Index->codepoint by immediate arithmetic only:
  idx 0..15  -> 32+idx        (32..47)
  idx 16..18 -> 66-idx        (50,49,48)
  idx 19..25 -> 205+idx       (224..230)
  idx 26..32 -> 206+idx       (232..238)
Same cave slot (79B), reader stub @0x1abe21 untouched, rest of
v22d byte-identical. No memory operand, no rip-relative in stub.
"""
import hashlib, pathlib, subprocess, sys, zipfile
from keystone import Ks, KS_ARCH_X86, KS_MODE_64
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

ENG = pathlib.Path(__file__).resolve().parent.parent
PATCH = ENG / 'patch'
def sha(b): return hashlib.sha256(b).hexdigest()

BUTTONS = [32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,50,49,48,
           224,225,226,227,228,229,230,232,233,234,235,236,237,238]
def arith(i):
    return 32+i if i <= 15 else 66-i if i <= 18 else 205+i if i <= 25 else 206+i
assert [arith(i) for i in range(33)] == BUTTONS

elf_b = bytearray((ENG / 'sr1-v22d-fixed-buttons.prx').read_bytes())
assert sha(bytes(elf_b)) == '85af0e7dbd2442a9020dcbfef8fd161cf04a1dc07456f8b2fe91e6aac903a5fe'
before = bytes(elf_b)
CAVE, SLOT = 0x1abdd2, 79
# anchors: v22d lookup stub head + table, reader stub untouched
assert before[CAVE+0x4000:CAVE+0x4000+SLOT].hex() == (
    '81ff00e20000722181ff20e200007719488d051700000081ef00e20000'
    '0fb63c3841b801000000eb98e98bfeffff' + bytes(BUTTONS).hex())
assert before[0x1abe21+0x4000:0x1abe21+0x4000+47].hex() == \
    '31c989d883f828720783e828ffc1ebf481c100e200004c8b65b84c8b75b0488b5dd0b80100000041890ee9b8d2ffff'

ks = Ks(KS_ARCH_X86, KS_MODE_64)
asm = """
    cmp edi, 0xE200
    jb orig
    lea eax, [rdi - 0xE200]
    cmp eax, 32
    ja orig
    cmp eax, 15
    jbe add32
    cmp eax, 18
    jbe rev66
    cmp eax, 25
    jbe add205
    lea edi, [rax + 206]
    jmp done
add32:
    lea edi, [rax + 32]
    jmp done
rev66:
    mov edi, 66
    sub edi, eax
    jmp done
add205:
    lea edi, [rax + 205]
done:
    push 1
    pop r8
    jmp 0x1abd93
orig:
    jmp 0x1abc8b
"""
code, _ = ks.asm(asm, addr=CAVE)
stub = bytes(code)
assert len(stub) <= SLOT, len(stub)
stub_padded = stub + b'\x90' * (SLOT - len(stub))
elf_b[CAVE+0x4000:CAVE+0x4000+SLOT] = stub_padded

# static check: no memory operand / rip-relative in new stub or reader
md = Cs(CS_ARCH_X86, CS_MODE_64)
for va, blob in [(CAVE, stub), (0x1abe21, before[0x1abe21+0x4000:0x1abe21+0x4000+47])]:
    for ins in md.disasm(blob, va):
        print(hex(ins.address), ins.bytes.hex(), ins.mnemonic, ins.op_str)
        assert 'rip' not in ins.op_str, ins
        if '[' in ins.op_str and ins.mnemonic != 'lea':  # lea computes, never reads
            assert 'rbp' in ins.op_str or ins.op_str.startswith('dword ptr [r14]'), \
                ('data read outside stack', ins)
print('static XO check OK: no rip-relative, only [rbp] stack reads')

diff = [i-0x4000 for i in range(len(elf_b)) if elf_b[i] != before[i]]
assert diff and all(CAVE <= x < CAVE+SLOT for x in diff), [hex(x) for x in diff]
print('lookup stub', hex(CAVE), len(stub), stub.hex(), 'diff bytes', len(diff))

elf = ENG / 'sr1-v22e-fixed-buttons.prx'
elf.write_bytes(bytes(elf_b))
print(elf.name, len(elf_b), sha(bytes(elf_b)))
signed = ENG / 'sr1-v22e-fixed-buttons-signed.prx'
subprocess.run([sys.executable, str(PATCH/'make_fself.py'), str(elf), str(signed)],
               check=True, capture_output=True, text=True)
sb = signed.read_bytes()
assert sb[:4] == bytes.fromhex('4f153d1d')
print(signed.name, len(sb), sha(sb))

zin = zipfile.ZipFile(ENG/'sr1-fa-dialogue-fa-tutorial-fixed-buttons-v22d.zip')
items = [(n, zin.read(n)) for n in zin.namelist()]; zin.close()
assert len(items) == 391
zp = ENG/'sr1-fa-dialogue-fa-tutorial-fixed-buttons-v22e.zip'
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
      'entries 391 testzip OK changed vs v22d:', changed)
