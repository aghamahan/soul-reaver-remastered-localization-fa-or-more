from keystone import *
ks=Ks(KS_ARCH_X86,KS_MODE_64)
def asm(s,va):
 b,_=ks.asm(s,va); return bytes(b)
patches={
0x171de4: asm("jmp 0x172804",0x171de4),
0x172804: asm("mov rcx,[r10+0x40]; push rdx; xor edx,edx; jmp 0x174467",0x172804),
0x174467: asm("cmp rcx,[r12+rdx*8]; jb 0x174e84; jmp 0x1603ca",0x174467),
0x1603ca: asm("cmp [r12+rdx*8+8],rcx; ja 0x15e64f; jmp 0x174e90",0x1603ca),
0x15e64f: asm("test byte ptr [rsi+rdx],0x40; je 0x15fa6f; jmp 0x174e84",0x15e64f),
0x15fa6f: asm("mov dword ptr [r10+0x30],1; jmp 0x174e84",0x15fa6f),
0x174e84: asm("pop rdx; pop rsi; pop rax; jmp 0x6fc20",0x174e84),
0x174e90: asm("inc edx; cmp edx,eax; jb 0x174467; jmp 0x174e84",0x174e90),
}
for va,b in patches.items(): print(hex(va),len(b),b.hex())
import subprocess,sys
subprocess.check_call([sys.executable,"make_v3_patch.py","onix-hub-v18.elf","/tmp/v4.elf"],cwd="~/workspace/onix-hub-fix")
d=bytearray(open("/tmp/v4.elf","rb").read())
orig=open("~/workspace/onix-hub-fix/onix-hub-v18.elf","rb").read()
for va,b in patches.items():
 if va!=0x171de4:
  assert all(orig[va+0x4000+i]==0xcc for i in range(len(b))),(hex(va),orig[va+0x4000:va+0x4000+len(b)].hex())
 d[va+0x4000:va+0x4000+len(b)]=b
open("/tmp/v4.elf","wb").write(d)
print("ok")
