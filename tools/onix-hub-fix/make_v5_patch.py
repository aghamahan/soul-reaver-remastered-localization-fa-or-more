#!/usr/bin/env python3
"""Onix Hub v18 NAPS fix v5.
v3 terminal-marking cave kept, but its mid-loop gap_before mutation removed
(it broke serializer 16-entry alignment lookahead -> generator rejected).
Instead a pre-pass at serializer entry (0x6fb30) sets gap_before=1 on the
first present span after a 0x40 continuation segment, before the loop, so
alignment lookahead counts the forced RUN. File offset = VA + 0x4000."""
import sys
from keystone import Ks, KS_ARCH_X86, KS_MODE_64
ks = Ks(KS_ARCH_X86, KS_MODE_64)
def asm(s, va):
    b, _ = ks.asm(s, va); return bytes(b)

# v3 patches (terminal marking), unchanged
V3 = {
0x6fe14:'e9b840120090',
0x193ed1:'4584db0f8546bdedff5056488b45c8488b70104885f60f848356fdff4c8b60088b4018ffc831d2e91de1ffff',
0x19201a:'493b0cd40f824c75fdff49394cd4080f863775fdfff60416400f853e75fdffe92375fdff',
0x169561:'e90a000000ffc239c20f8288a902005e58e9a368f0ff41b301e962220000',
0x16b7e1:'ba0100000041c7422800000000488d47014c39c00f83f1650000e9e4650000',
0x171de4:'41c74230010000005e58e92ddeefff',
}
DONE=0x168eae; NEXT=0x74f9db; LOOP=0x174e84; F=0x160e2a; F2=0x1603ca
CHUNKS = [  # (va, capacity, asm)
 # serializer entry hook: displaced push rbp;mov rbp,rsp;push r15 (6 bytes)
 (0x6fb30, 6, "jmp 0x74dfbe; nop"),
 # A: preserve args, validate, init k=0
 (0x74dfbe, 50, f"push rax;push rcx;push rdx;push rsi;push rdi;push r8;"
   f"test rdi,rdi;je {DONE:#x};cmp dword ptr [rdi+24],2;jb {DONE:#x};"
   f"cmp rdx,2;jb {DONE:#x};xor ecx,ecx;jmp 0x172804"),
 # B: bounds=r9 flags=r10 nbounds-1=r11 prev=r8 i=rdi
 (0x172804, 28, "mov r9,[rdi+8];mov r10,[rdi+16];mov r11d,[rdi+24];dec r11d;"
   "xor r8d,r8d;xor edi,edi;jmp 0x174e84"),
 # C loop: rax = spans[i].logical (span 0x30, logical +0x10)
 (LOOP, 28, "lea rax,[rdi+rdi*2];shl rax,4;mov rax,[rsi+rax+16];jmp 0x174467"),
 # D advance segment k while bounds[k+1] <= logical
 (0x174467, 25, "cmp rcx,r11;jae 0x16f5ef;cmp rax,[r9+rcx*8+8];jb 0x16f5ef;"
   "inc rcx;jmp 0x174467"),
 # E in-gap? k<nbounds-1 and flags[k]&0x40
 (0x16f5ef, 17, f"cmp rcx,r11;jae {F:#x};jmp 0x15fa6f"),
 (0x15fa6f, 17, f"test byte ptr [r10+rcx],0x40;jne 0x15e64f;jmp {F:#x}"),
 (0x15e64f, 17, f"mov r8d,1;jmp {NEXT:#x}"),
 # F not-gap: if prev was gap, set spans[i].gap_before byte = 1, clear prev
 (F, 22, f"test r8d,r8d;je {NEXT:#x};lea rax,[rdi+rdi*2];add rax,rax;jmp {F2:#x}"),
 (F2, 22, f"mov byte ptr [rsi+rax*8],1;xor r8d,r8d;jmp {NEXT:#x}"),
 # next span
 (NEXT, 21, f"inc rdi;cmp rdi,rdx;jb {LOOP:#x};jmp {DONE:#x}"),
 # done: restore, displaced prologue, enter serializer
 (DONE, 18, "pop r8;pop rdi;pop rsi;pop rdx;pop rcx;pop rax;"
   "push rbp;mov rbp,rsp;push r15;jmp 0x6fb36"),
 # v3 cave tail: skip mid-loop gap_before mutation, go to pop sequence
 (0x171de4, 8, "jmp 0x171dec"),
]
def main(src='onix-hub-v18.elf', dst='/tmp/onix-hub-v5.elf'):
    orig = open(src,'rb').read(); data = bytearray(orig)
    for va,hx in V3.items():
        b=bytes.fromhex(hx); data[va+0x4000:va+0x4000+len(b)]=b
    for va,cap,s in CHUNKS:
        b=asm(s,va)
        assert len(b)<=cap,(hex(va),len(b),cap)
        if va not in (0x6fb30,0x171de4):
            assert all(orig[va+0x4000+i]==0xcc for i in range(len(b))),(hex(va),orig[va+0x4000:va+0x4000+len(b)].hex())
        data[va+0x4000:va+0x4000+len(b)]=b
        print(hex(va),len(b),'/',cap,b.hex())
    open(dst,'wb').write(data); print(dst)
if __name__=='__main__':
    main(*sys.argv[1:3])
