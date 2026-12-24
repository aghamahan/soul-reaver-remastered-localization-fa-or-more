# Diagnostic-only variants of v4 ELF: NOP one post-loop check at a time.
import sys
src=open('~/workspace/your_files/onix-hub-v18-naps-fix-v4/onix-hub.elf','rb').read()
def patch(name, edits):
    d=bytearray(src)
    for va,old,new in edits:
        off=va+0x4000
        assert d[off:off+len(old)]==old,(name,hex(va),d[off:off+len(old)].hex(),old.hex())
        d[off:off+len(new)]=new
    open(f'~/workspace/onix-hub-fix/v5a/diag_{name}.elf','wb').write(d)
    print(name,'ok')
# multiple-16: 6fe83 je 704b9 (0f 84 30 06 00 00) -> nop*6
patch('no16',[(0x6fe83,bytes.fromhex('0f8430060000'),b'\x90'*6)])
# consecutive RUN: 6fec4 jmp 704b9 (e9 f0 05 00 00) -> nop*5 (fallthrough to 6fec9)
patch('noconsec',[(0x6fec4,bytes.fromhex('e9f0050000'),b'\x90'*5)])
# AFID delta: 704b7 je 704e4 (74 2b) -> jmp 704e4 (eb 2b)
patch('nodelta',[(0x704b7,bytes.fromhex('742b'),bytes.fromhex('eb2b'))])
# capacity: 6ff64 ja 704b9 (0f 87 4f 05 00 00) -> nop*6
patch('nocap',[(0x6ff64,bytes.fromhex('0f874f050000'),b'\x90'*6)])
# model ac>15: 6fefa ja 704b9 (0f 87 b9 05 00 00) -> nop*6
patch('noac',[(0x6fefa,bytes.fromhex('0f87b9050000'),b'\x90'*6)])
# rcx-preserve: cave 172804 push rcx; mov rcx,[r10+0x40]; push rdx; xor edx,edx; jmp 174467
# bytes: 51 49 8b 4a 40 52 31 d2 e9 52 1c 00 00  (jmp rel from 17280d+5=172812 to 174467 = 0x1c55? compute below)
import struct
def jmp(va,target): return b'\xe9'+struct.pack('<i',target-(va+5))
cave=b'\x51\x49\x8b\x4a\x40\x52\x31\xd2'+jmp(0x17280c,0x174467)
# exit 174e84: pop rdx; pop rcx; pop rsi; pop rax; jmp 6fc20
exit_=b'\x5a\x59\x5e\x58'+jmp(0x174e88,0x6fc20)
patch('rcxfix',[(0x172804,bytes.fromhex('498b4a405231d2e9571c0000'),cave),
                (0x174e84,bytes.fromhex('5a5e58e994adefff'),exit_)])
