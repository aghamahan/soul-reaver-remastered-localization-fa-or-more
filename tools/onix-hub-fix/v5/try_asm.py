from keystone import *
ks=Ks(KS_ARCH_X86,KS_MODE_64)
def asm(s,va):
 b,_=ks.asm(s,va); return bytes(b)
chunks={
'A':(0x74dfbe,50,"push rax;push rcx;push rdx;push rsi;push rdi;push r8;test rdi,rdi;je 0x16b7f3;test rsi,rsi;je 0x16b7f3;cmp rdx,2;jb 0x16b7f3;xor ecx,ecx;xor r8d,r8d;xor edi,edi;jmp 0x172804"),
'B':(0x172804,28,"mov r9,[rdi+8];mov r10,[rdi+16];mov r11d,[rdi+24];dec r11d;cmp r11d,1;jb 0x16b7f3;jmp 0x174e84"),
'C':(0x174e84,28,"lea rax,[rdi+rdi*2];shl rax,4;mov rax,[rsi+rax+16];jmp 0x174467"),
'D':(0x174467,25,"cmp rcx,r11;jae 0x171df3;cmp rax,[r9+rcx*8+8];jb 0x171df3;inc rcx;jmp 0x174467"),
'E':(0x171df3,13,"test r8d,r8d;je 0x16b7e1"),
'F':(0x16b7f3,13,"pop r8;pop rdi;pop rsi;pop rdx;pop rcx;pop rax;push rbp;mov rbp,rsp;push r15;jmp 0x6fb36"),
}
for k,(va,cap,s) in chunks.items():
 b=asm(s,va); print(k,len(b),cap,b.hex())
