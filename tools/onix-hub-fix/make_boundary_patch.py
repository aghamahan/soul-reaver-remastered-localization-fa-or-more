import struct,sys
sys.path.insert(0,'~/workspace/tools/fa-loc/venv/lib/python3.12/site-packages')
from keystone import Ks,KS_ARCH_X86,KS_MODE_64
ks=Ks(KS_ARCH_X86,KS_MODE_64)
def asm(s):
    b,_=ks.asm(s); return bytes(b)
# cave code, entered via jmp from 0x87d50, returns via jmp 0x87d50+5? original first 5 bytes: push rbp; mov rbp,rsp; push r15 (55 48 89 e5 41) not clean.
# Instead hook at 0x87d61 (movq $0,(%rsi), 7 bytes) after prologue; cave must execute it then jmp 0x87d68.
items=[
 ('push rax',None),('push rcx',None),('push rdx',None),('push r8',None),('push r9',None),('push r10',None),('push r11',None),
 ('mov rax, qword ptr [rdi+0x20]',None),('test rax, rax',None),('je','done'),
 ('mov rcx, qword ptr [rdi+0x28]',None),('test rcx, rcx',None),('je','done'),
 ('mov r8, qword ptr [rdi]',None),('test r8, r8',None),('je','done'),
 ('mov edx, dword ptr [rdi+0x30]',None),('cmp edx, 3',None),('jb','done'),
 ('dec edx',None),('mov r9d, 1',None),
 ('segloop:',None),('cmp r9d, edx',None),('jae','done'),
 ('test byte ptr [rcx+r9], 0x40',None),('je','segnext'),
 ('mov r10, qword ptr [rax+r9*8]',None),('xor r11d, r11d',None),
 ('spanloop:',None),('cmp r11, qword ptr [rdi+8]',None),('jae','segnext'),
 ('mov rax, r11',None),('imul rax, rax, 0x30',None),('cmp qword ptr [r8+rax], r10',None),('je','clear'),
 ('inc r11',None),('jmp','spanloop'),
 ('clear:',None),('and byte ptr [rcx+r9], 0xbf',None),('mov rax, qword ptr [rdi+0x20]',None),
 ('segnext:',None),('mov rax, qword ptr [rdi+0x20]',None),('inc r9d',None),('jmp','segloop'),
 ('done:',None),('pop r11',None),('pop r10',None),('pop r9',None),('pop r8',None),('pop rdx',None),('pop rcx',None),('pop rax',None),
 ('mov qword ptr [rsi], 0',None),('jmp',0x87d68),
]
sizes=[]
for s,t in items:
    if s.endswith(':'): sizes.append(0)
    elif t is not None and s in ('je','jb','jae'): sizes.append(6)
    elif s=='jmp': sizes.append(5)
    else: sizes.append(len(asm(s)))
caves=[(0x193ed1,47),(0x19201a,38),(0x169561,31),(0x16b7e1,31),(0x171de4,28),(0x172804,28),(0x174e84,28),(0x174467,25)]
chunks=[];i=0
for addr,cap in caves:
    limit=cap-5; start=i; used=0
    while i<len(items) and used+sizes[i]<=limit:
        used+=sizes[i];i+=1
    chunks.append((addr,cap,start,i,used))
    if i>=len(items):break
assert i>=len(items),(i,len(items),chunks)
label={};item_addr=[None]*len(items)
for addr,cap,start,end,used in chunks:
    pos=addr
    for j in range(start,end):
        item_addr[j]=pos
        if items[j][0].endswith(':'):label[items[j][0][:-1]]=pos
        pos+=sizes[j]
patches={}
for ci,(addr,cap,start,end,used) in enumerate(chunks):
    buf=bytearray()
    for j in range(start,end):
        s,t=items[j]
        if s.endswith(':'):continue
        if t is not None and s in ('je','jb','jae'):
            op={'je':0x84,'jb':0x82,'jae':0x83}[s]
            buf+=bytes([0x0f,op])+struct.pack('<i',label[t]-(item_addr[j]+6))
        elif s=='jmp':
            target=label[t] if isinstance(t,str) else t
            buf+=b'\xe9'+struct.pack('<i',target-(item_addr[j]+5))
        else:buf+=asm(s)
    if end<len(items):
        buf+=b'\xe9'+struct.pack('<i',chunks[ci+1][0]-(addr+len(buf)+5))
    assert len(buf)<=cap,(hex(addr),len(buf),cap)
    patches[addr]=bytes(buf)
site=0x87d61
patches[site]=b'\xe9'+struct.pack('<i',chunks[0][0]-(site+5))+b'\x90\x90'
for a in sorted(patches):print(hex(a),len(patches[a]),patches[a].hex())
