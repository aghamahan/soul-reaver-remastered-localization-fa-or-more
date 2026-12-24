import json,pathlib,struct
from unicorn import *
from unicorn.x86_const import *
ENG=pathlib.Path.home()/'workspace/soul-reaver-translation/sr1/engine'
LAY=json.loads((ENG/'patch/v15_layout.json').read_text()); E=LAY['v15-settings-menu-og']['entries']
STACK,SENT,IN=0x70000000,0x60000000,0x70009000
d=(ENG/'sr1-v15-settings-menu-og.prx').read_bytes()
def run(cb,s,flag,ecx,scale,x=15,y=20):
 uc=Uc(UC_ARCH_X86,UC_MODE_64)
 uc.mem_map(0,0x1ac000,UC_PROT_EXEC); uc.mem_write(0,d[0x4000:0x4000+0x1ac000])
 uc.mem_map(0x1ac000,0x80000,UC_PROT_READ); uc.mem_write(0x1ac000,d[0x1b0000:0x1b0000+0x80000])
 uc.mem_map(STACK,0x10000,UC_PROT_READ|UC_PROT_WRITE); uc.mem_map(SENT,0x1000,UC_PROT_EXEC)
 quads=[]; OBJ=STACK+0x8000
 # host object: +8 callback, +80 width, +88 height, +510 utf8 decode
 for off,stub in [(8,SENT+0x100),(0x80,SENT+0x200),(0x88,SENT+0x300),(0x510,SENT+0x400)]:
  uc.mem_write(OBJ+off,struct.pack('<Q',stub))
 uc.mem_write(OBJ+0xd14,struct.pack('<i',0))  # language/mode field
 uc.mem_write(OBJ+0xbd4,struct.pack('<i',0))
 def ret(uc,val):
  rsp=uc.reg_read(UC_X86_REG_RSP); r,=struct.unpack('<Q',bytes(uc.mem_read(rsp,8)))
  uc.reg_write(UC_X86_REG_RAX,val); uc.reg_write(UC_X86_REG_RSP,rsp+8); uc.reg_write(UC_X86_REG_RIP,r)
 def hook(uc,addr,size,data):
  if addr==SENT+0x100: ret(uc,cb)
  elif addr==SENT+0x200: ret(uc,1920)
  elif addr==SENT+0x300: ret(uc,1080)
  elif addr==SENT+0x400:
   rdi=uc.reg_read(UC_X86_REG_RDI); rsi=uc.reg_read(UC_X86_REG_RSI)
   b=bytes(uc.mem_read(rsi,8)); 
   if b[0]<0x80: cp,n=b[0],1
   elif b[0]>>5==6: cp,n=((b[0]&31)<<6)|(b[1]&63),2
   elif b[0]>>4==14: cp,n=((b[0]&15)<<12)|((b[1]&63)<<6)|(b[2]&63),3
   else: cp,n=((b[0]&7)<<18)|((b[1]&63)<<12)|((b[2]&63)<<6)|(b[3]&63),4
   uc.mem_write(rdi,struct.pack('<i',cp)); ret(uc,n)
  elif addr==0x1a45a0: ret(uc,0)
  elif addr in (0x1a947a,0x1a9375,0x1a949e):
   uc.reg_write(UC_X86_REG_RIP,addr+{0x1a947a:9,0x1a9375:6,0x1a949e:9}[addr])
  elif addr==0x1aab10:
   key=uc.reg_read(UC_X86_REG_RDI); base=uc.reg_read(UC_X86_REG_RSI); n=uc.reg_read(UC_X86_REG_RDX); sz=uc.reg_read(UC_X86_REG_RCX)
   kv,=struct.unpack('<i',bytes(uc.mem_read(key,4))); found=0
   lo,hi=0,n
   while lo<hi:
    mid=(lo+hi)//2; v,=struct.unpack('<i',bytes(uc.mem_read(base+mid*sz,4)))
    if v<kv: lo=mid+1
    elif v>kv: hi=mid
    else: found=base+mid*sz; break
   ret(uc,found)
  elif addr==0x1a52e0:
   geo=uc.reg_read(UC_X86_REG_RDI); cls=uc.reg_read(UC_X86_REG_RSI)&0xffffffff
   entry=struct.unpack('<7i',bytes(uc.mem_read(geo,28)))
   quads.append((hex(geo),cls,entry,cls+entry[0],hex(uc.reg_read(UC_X86_REG_R9)&0xffffffff)))
   ret(uc,0)
 last=[]
 uc.hook_add(UC_HOOK_CODE,lambda uc,a,sz,d:(last.append(a),last.__delitem__(slice(0,-30))))
 for a in [SENT+0x100,SENT+0x200,SENT+0x300,SENT+0x400,0x1a52e0,0x1a947a,0x1a9375,0x1a949e,0x1aab10,0x1a45a0]: uc.hook_add(UC_HOOK_CODE,hook,begin=a,end=a)
 canary=0x22c1f8; uc.mem_map(canary&~0xfff,0x2000,UC_PROT_READ|UC_PROT_WRITE)
 uc.mem_write(canary,struct.pack('<Q',STACK+0x8100)); uc.mem_write(STACK+0x8100,struct.pack('<Q',0x1122334455667788))
 for g in [0x36bbb48]:
  uc.mem_map(g&~0xfff,0x1000,UC_PROT_READ|UC_PROT_WRITE); uc.mem_write(g,struct.pack('<Q',OBJ))
 # host width dword at 0x36bbb34 (same page)
 uc.mem_write(0x36bbb34,struct.pack('<i',0))
 uc.mem_write(IN,s.encode()+b'\0'); rsp=STACK+0x7000; uc.mem_write(rsp,struct.pack('<Q',SENT))
 for r,v in [(UC_X86_REG_RSP,rsp),(UC_X86_REG_RDI,IN),(UC_X86_REG_RSI,flag),(UC_X86_REG_RDX,0x99),(UC_X86_REG_RCX,ecx)]: uc.reg_write(r,v)
 for r,v in zip([UC_X86_REG_XMM0,UC_X86_REG_XMM1,UC_X86_REG_XMM2,UC_X86_REG_XMM3],[x,y,scale,0]):
  uc.reg_write(r,struct.unpack('<Q',struct.pack('<fI',v,0))[0])
 try:
  uc.emu_start(E['blob_start'],SENT,count=1000000); print(f'cb={cb} s={s} flag={flag:#x} ecx={ecx:#x} scale={scale} quads={quads} last={[hex(x) for x in last]}')
 except Exception as e: print(f'cb={cb} ERR {e} rip={hex(uc.reg_read(UC_X86_REG_RIP))} quads={quads} last={[hex(x) for x in last]}')
for cb in [0,1,2]:
 run(cb,'تنظیمات',0,0x200,0.75)
 run(cb,'تأیید',0x80,0,0.5)
 run(cb,'فشار دهید',0,0,0.75)
