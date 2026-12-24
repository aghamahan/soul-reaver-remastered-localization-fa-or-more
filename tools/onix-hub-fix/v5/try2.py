from keystone import *
ks=Ks(KS_ARCH_X86,KS_MODE_64)
def asm(s,va):
 b,_=ks.asm(s,va); return bytes(b)
chunks={
'V1':(0x193ed1,47,"test r11b,r11b;jne 0x6fc20;push rax;push rsi;mov rax,[rbp-0x38];mov rsi,[rax+16];mov r12,[rax+8];mov eax,[rax+24];dec eax;xor edx,edx;jmp 0x19201a"),
'V2':(0x19201a,38,"cmp rcx,[r12+rdx*8];jb 0x169561;cmp [r12+rdx*8+8],rcx;jbe 0x169570;test byte ptr [rsi+rdx],0x40;je 0x169561;mov r11b,1;mov edx,1;mov dword ptr [r10+0x28],0;pop rsi;pop rax;jmp 0x6fc20"),
'V3':(0x169561,31,"pop rsi;pop rax;jmp 0x6fe1a;inc edx;cmp edx,eax;jb 0x19201a;jmp 0x169561"),
'A':(0x74dfbe,50,"push rax;push rcx;push rdx;push rsi;push rdi;push r8;test rdi,rdi;je 0x171de4;cmp dword ptr [rdi+24],2;jb 0x171de4;cmp rdx,2;jb 0x171de4;xor ecx,ecx;jmp 0x172804"),
'B':(0x172804,28,"mov r9,[rdi+8];mov r10,[rdi+16];mov r11d,[rdi+24];dec r11d;xor r8d,r8d;xor edi,edi;jmp 0x174e84"),
'C':(0x174e84,28,"lea rax,[rdi+rdi*2];shl rax,4;mov rax,[rsi+rax+16];jmp 0x174467"),
'D':(0x174467,25,"cmp rcx,r11;jae 0x16b7e1;cmp rax,[r9+rcx*8+8];jb 0x16b7e1;inc rcx;jmp 0x174467"),
'E':(0x16b7e1,31,"cmp rcx,r11;jae 0x171df3;test byte ptr [r10+rcx],0x40;je 0x171df3;mov r8d,1;jmp 0x171df3"),
'F':(0x171df3,13,"test r8d,r8d;je 0x171de4"),
'G':(0x171de4,15,"pop r8;pop rdi;pop rsi;pop rdx;pop rcx;pop rax;push rbp;mov rbp,rsp;push r15;jmp 0x6fb36"),
}
for k,(va,cap,s) in chunks.items():
 b=asm(s,va); print(k,len(b),cap,b.hex())
