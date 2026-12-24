#!/usr/bin/env python3
import ctypes, struct
print('== Unicorn x86-64 ==')
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RBX
from unicorn.x86_const import UC_X86_REG_RSP
mu=Uc(UC_ARCH_X86,UC_MODE_64); mu.mem_map(0x1000000,0x1000); mu.mem_map(0x2000000,0x1000)
mu.reg_write(UC_X86_REG_RSP,0x2000800); mu.mem_write(0x2000800,struct.pack('<Q',0x1000000+16))
mu.mem_write(0x1000000,bytes.fromhex('b82a000000' '48c7c310000000' '4801d8' 'c3')) # mov eax,42; mov rbx,16; add rax,rbx; ret
mu.emu_start(0x1000000,0x1000000+16)
print('rax=',mu.reg_read(UC_X86_REG_RAX),'rbx=',mu.reg_read(UC_X86_REG_RBX))
assert mu.reg_read(UC_X86_REG_RAX)==58

print('== Keystone assemble / Capstone disassemble ==')
from keystone import Ks,KS_ARCH_X86,KS_MODE_64
from capstone import Cs,CS_ARCH_X86,CS_MODE_64
enc,_=Ks(KS_ARCH_X86,KS_MODE_64).asm('mov rax, 42; add rax, rbx; ret')
code=bytes(enc); print(code.hex())
dis=list(Cs(CS_ARCH_X86,CS_MODE_64).disasm(code,0x1000))
for i in dis: print(hex(i.address),i.mnemonic,i.op_str)
assert [i.mnemonic for i in dis]==['mov','add','ret']

print('== LIEF read sr1.prx ==')
import lief, pathlib
p=pathlib.Path.home()/'workspace/soul-reaver-translation/sr1/engine/console/1/sr1.prx'
b=lief.parse(str(p)); print(type(b).__name__, b.header.machine_type, 'segments',len(b.segments),'sections',len(b.sections))
for s in list(b.segments)[:3]: print(s.type,hex(s.virtual_address),hex(s.virtual_size),s.flags)
assert len(b.segments)>0

print('== FriBidi + ICU bidi fa/en ==')
fb=ctypes.CDLL('libfribidi.so.0')
# fribidi_log2vis via ctypes: use fribidi_get_par_embedding_levels + reorder
text='سلام Raziel 123 خدای کهن'
# ICU
from icu import BreakIterator, Locale, UnicodeString
print('ICU locale fa:',Locale('fa').getDisplayName(Locale('en')))
# FriBidi visual order using python-bidi as cross-check + lib version
print('fribidi lib loaded:',fb._name)
from bidi.algorithm import get_display
vis=get_display(text); print('logical:',text); print('visual :',vis)
assert vis!=text and 'Raziel' in vis

print('ALL NEW TOOL TESTS OK')
