#!/usr/bin/env python3
import struct, pathlib
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UcError
from unicorn.x86_const import *
BASE=0x10000000; SIZE=0x400000
data=pathlib.Path.home().joinpath('workspace/soul-reaver-translation/sr1/engine/sr1-fa.prx').read_bytes()
mu=Uc(UC_ARCH_X86,UC_MODE_64)
mu.mem_map(BASE,SIZE)
mu.mem_write(BASE, data[0x4000:0x4000+SIZE])
STACK=BASE+0x300000; STR=BASE+0x310000; OUT=BASE+0x311000; PAGE=BASE+0x311100; SENT=BASE+0x320000
mu.mem_write(SENT,b'\xc3')
def call(va,args):
    mu.reg_write(UC_X86_REG_RSP,STACK)
    mu.mem_write(STACK,struct.pack('<Q',SENT))
    for r,v in zip([UC_X86_REG_RDI,UC_X86_REG_RSI,UC_X86_REG_RDX,UC_X86_REG_RCX,UC_X86_REG_R8],args):
        mu.reg_write(r,v)
    mu.emu_start(BASE+va,SENT,count=1000000)
    return mu.reg_read(UC_X86_REG_RAX) & 0xffffffff
for text in ['سلام','می‌شناسم','حفظ فضا عظیم','نگه داشتن برای پرواز','نیرویت','Raziel سلام 123']:
    b=text.encode()+b'\0'; mu.mem_write(STR,b)
    s=STR; cps=[]
    try:
        for _ in range(64):
            if mu.mem_read(s,1)==b'\0': break
            mu.mem_write(OUT,struct.pack('<i',-99)); mu.mem_write(PAGE,struct.pack('<i',0))
            n=call(0x1a8d20,[OUT,s,PAGE])
            cp=struct.unpack('<i',mu.mem_read(OUT,4))[0]
            cps.append(cp); s+=n if n>0 else 1
        print(repr(text),'->',[hex(c) if c>=0 else c for c in cps],'OK no crash')
    except UcError as e:
        print(repr(text),'CRASH',e,'rip',hex(mu.reg_read(UC_X86_REG_RIP)))
# lookup hook with PUA cp, serif class
try:
    layers=BASE+0x312000; count=BASE+0x312100
    r=call(0x1aa560,[0xE000,layers,count,1,0])
    print('lookup PUA serif ->',r,'count',struct.unpack('<i',mu.mem_read(count,4))[0],'OK no crash')
except UcError as e:
    print('lookup CRASH',e,'rip',hex(mu.reg_read(UC_X86_REG_RIP)))
