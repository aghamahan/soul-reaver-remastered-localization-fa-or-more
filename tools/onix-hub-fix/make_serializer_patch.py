#!/usr/bin/env python3
"""Assemble serializer gap-marking cave code and split across int3 padding caves.
Patch site 0x6fe14 (jne entry) -> jmp cave. Cave: if span already terminal,
go entry; else if span logical lies in a 0x40-flagged boundary segment, mark
entry terminal-like (r11b=1, edx=1) so parser does not count it as normal;
else normal length path. Registers preserved: rax, rsi. r12/r dx scratch."""
import struct, sys
sys.path.insert(0,'~/workspace/tools/fa-loc/venv/lib/python3.12/site-packages')
from keystone import Ks, KS_ARCH_X86, KS_MODE_64
ks=Ks(KS_ARCH_X86,KS_MODE_64)
def asm(s):
    b,_=ks.asm(s); return bytes(b)
items=[
 ('test r11b, r11b',None),('jne',0x6fc20),('push rax',None),('push rsi',None),
 ('mov rax, qword ptr [rbp-0x38]',None),('mov rsi, qword ptr [rax+0x10]',None),
 ('test rsi, rsi',None),('je','normal'),('mov r12, qword ptr [rax+8]',None),
 ('mov eax, dword ptr [rax]',None),('dec eax',None),('xor edx, edx',None),
 ('loop:',None),('cmp rcx, qword ptr [r12+rdx*8]',None),('jb','normal'),
 ('cmp qword ptr [r12+rdx*8+8], rcx',None),('jbe','next'),
 ('test byte ptr [rsi+rdx], 0x40',None),('jne','mark'),('jmp','normal'),
 ('next:',None),('inc edx',None),('cmp edx, eax',None),('jb','loop'),
 ('normal:',None),('pop rsi',None),('pop rax',None),('jmp',0x6fe1a),
 ('mark:',None),('mov r11b, 1',None),('mov edx, 1',None),('pop rsi',None),
 ('pop rax',None),('jmp',0x6fc20),
]
sizes=[]
for s,t in items:
    if s.endswith(':'): sizes.append(0)
    elif t is not None and s in ('jne','je','jb','jbe'): sizes.append(6)
    elif s=='jmp': sizes.append(5)
    else: sizes.append(len(asm(s)))
caves=[(0x193ed1,47),(0x19201a,38),(0x169561,31),(0x16b7e1,31),(0x171de4,28)]
# greedy split
chunks=[]; i=0
for ci,(addr,cap) in enumerate(caves):
    limit=cap-5
    start=i; used=0
    while i<len(items) and used+sizes[i]<=limit:
        used+=sizes[i]; i+=1
    chunks.append((addr,cap,start,i,used))
    if i>=len(items): break
assert i>=len(items), (i,len(items))
# label addresses
label_addr={}; item_addr=[None]*len(items)
for addr,cap,start,end,used in chunks:
    pos=addr
    for j in range(start,end):
        item_addr[j]=pos
        if items[j][0].endswith(':'): label_addr[items[j][0][:-1]]=pos
        pos+=sizes[j]
patches={}
for ci,(addr,cap,start,end,used) in enumerate(chunks):
    buf=bytearray()
    for j in range(start,end):
        s,t=items[j]
        if s.endswith(':'): continue
        if t is not None and s in ('jne','je','jb','jbe'):
            target=label_addr[t] if isinstance(t,str) else t
            op={'jne':0x85,'je':0x84,'jb':0x82,'jbe':0x86}[s]
            buf+=bytes([0x0f,op])+struct.pack('<i',target-(item_addr[j]+6))
        elif s=='jmp':
            target=label_addr[t] if isinstance(t,str) else t
            buf+=b'\xe9'+struct.pack('<i',target-(item_addr[j]+5))
        else:
            buf+=asm(s)
    if end<len(items):
        nxt=chunks[ci+1][0]
        buf+=b'\xe9'+struct.pack('<i',nxt-(addr+len(buf)+5))
    assert len(buf)<=cap,(hex(addr),len(buf),cap)
    patches[addr]=bytes(buf)
# site patch
site=0x6fe14
patches[site]=b'\xe9'+struct.pack('<i',chunks[0][0]-(site+5))+b'\x90'
if __name__=='__main__':
    for addr in sorted(patches):
        print(hex(addr),len(patches[addr]),patches[addr].hex())
