#!/usr/bin/env python3
"""SR2 v1: slim serif-only port of SR1 v22e lessons.
Menu/settings English, dialogue+tutorial Persian, button icons,
literal ASCII page0, no data read from PH0 (XO).
Hooks: draw 0x581590 measure 0x580f80 layout 0x581ef0 lookup 0x5829b0
reader tail 0x581258. Code cave PH0 end 0x582ff0..0x584000 (4112B),
rodata cave PH1 end 0x670480..0x674000. Segment filesz/memsz extended
to page end, flags unchanged (PH0 X-only, PH1 R-only).
Serif geometry 0x626d10 page1 pool patched from atlas_v7 (identical
tables SR1/SR2 verified byte-wise). Menu geometry untouched.
"""
import struct, subprocess, hashlib, pathlib, zipfile, json, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]  # soul-reaver-translation
SR2 = ROOT / 'sr2'; ENG = SR2 / 'engine'; PATCH = ENG / 'patch'
SR1ENG = ROOT / 'sr1/engine'
SRC = SR1ENG / 'console/2/sr2.prx'
ORIG_SHA = 'ecc20f0848c46f4eca6aeeb4b43b4d3193f76a7895d90d1020883ce2fc5f95d6'
CODE_VA, CODE_END = 0x582ff0, 0x584000
RO_VA, RO_END = 0x670480, 0x674000
HOOKS = [(0x581590,'blob_start'),(0x580f80,'width_entry'),
         (0x581ef0,'layout_entry'),(0x5829b0,'lookup_entry')]
ORIG = {'orig_draw6':0x581596,'orig_width6':0x580f86,
        'orig_lookup6':0x5829b6,'orig_layout6':0x581ef6}
SERIF_GEO_VA = 0x626d10
def sha(b): return hashlib.sha256(b).hexdigest()

def build_blob():
    subprocess.run(['gcc','-Os','-fPIC','-fno-plt','-fvisibility=hidden',
        '-fno-stack-protector','-fno-builtin','-fno-asynchronous-unwind-tables',
        '-nostdlib','-DFA_MODE=2','-c','fa_hook4.c','-o','fa_hook4.o'],
        cwd=PATCH, check=True)
    subprocess.run(['gcc','-DFA_MODE=2','-c','entry4.S','-o','entry4.o'],
                   cwd=PATCH, check=True)
    subprocess.run(['ld','-r','entry4.o','fa_hook4.o','-o','blob.o'],
                   cwd=PATCH, check=True)
    return (PATCH/'blob.o').read_bytes()

def parse_elf(d):
    e_shoff, = struct.unpack_from('<Q', d, 0x28)
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', d, 0x3a)
    secs = []
    for i in range(e_shnum):
        name,typ,flags,addr,off,size,link,info,align,entsize = \
            struct.unpack_from('<IIQQQQIIQQ', d, e_shoff+i*e_shentsize)
        secs.append(dict(name=name,type=typ,flags=flags,addr=addr,off=off,
                         size=size,link=link,info=info))
    shstr = secs[e_shstrndx]
    def sname(n):
        end = d.index(b'\0', shstr['off']+n)
        return d[shstr['off']+n:end].decode()
    for s in secs: s['sname'] = sname(s['name'])
    syms = []
    for s in secs:
        if s['sname'] == '.symtab':
            strtab = secs[s['link']]
            for i in range(s['size']//24):
                nm,info,other,shndx,val,size = struct.unpack_from(
                    '<IBBHQQ', d, s['off']+i*24)
                end = d.index(b'\0', strtab['off']+nm) if nm else strtab['off']
                syms.append(dict(name=d[strtab['off']+nm:end].decode(),
                                 shndx=shndx, val=val))
    return secs, syms

def make_parts():
    d = build_blob(); secs, syms = parse_elf(d)
    by_name = {s['sname']: s for s in secs}
    assert by_name.get('.bss',{'size':0})['size'] == 0
    assert '.data' not in by_name or by_name['.data']['size'] == 0
    code = bytearray(); ro = bytearray(); layout = {}
    for s in secs:
        if not (s['flags'] & 0x2) or s['size'] == 0: continue
        if s['flags'] & 0x4:
            layout[s['sname']] = CODE_VA + len(code)
            code += d[s['off']:s['off']+s['size']]
        else:
            assert not (s['flags'] & 0x1), s['sname']
            layout[s['sname']] = RO_VA + len(ro)
            ro += d[s['off']:s['off']+s['size']]
    assert len(code) <= CODE_END-CODE_VA, len(code)
    assert len(ro) <= RO_END-RO_VA, len(ro)
    def sym_va(sym):
        if sym['name'] in ORIG: return ORIG[sym['name']]
        if secs[sym['shndx']]['sname'] not in layout: return sym['val']
        return layout[secs[sym['shndx']]['sname']] + sym['val']
    for s in secs:
        if s['type'] != 4: continue
        target = secs[s['info']]
        if target['sname'] not in layout: continue
        tva = layout[target['sname']]
        buf, base = (code,CODE_VA) if CODE_VA <= tva < CODE_END else (ro,RO_VA)
        for i in range(s['size']//24):
            off,info,add = struct.unpack_from('<QQq', d, s['off']+i*24)
            struct.pack_into('<i', buf, tva-base+off,
                             sym_va(syms[info>>32]) + add - (tva+off))
    entries = {s['name']: sym_va(s) for s in syms if s['name'] in
               ('blob_start','width_entry','lookup_entry','layout_entry',
                'reader_entry','fa_transform','hook_lookup_full','fa_layout')}
    return bytes(code), bytes(ro), layout, entries

def jmp32(src,dst): return b'\xe9'+struct.pack('<i', dst-(src+5))

def build():
    code, ro, layout, entries = make_parts()
    print('code',len(code),'/',CODE_END-CODE_VA,'rodata',len(ro),
          'entries',{k:hex(v) for k,v in entries.items()})
    data = bytearray(SRC.read_bytes())
    assert len(data)==7120924 and sha(bytes(data))==ORIG_SHA
    ph = [struct.unpack_from('<IIQQQQQQ', data, 0x40+i*56) for i in range(14)]
    assert ph[0][:6]==(1,1,0x4000,0,0,0x582ff0) and ph[0][6]==0x582ff0, ph[0]
    assert ph[1][:6]==(1,4,0x588000,0x584000,0x584000,0xec480) and ph[1][6]==0xec480, ph[1]
    assert set(data[CODE_VA+0x4000:CODE_END+0x4000])=={0}
    assert set(data[RO_VA+0x4000:RO_END+0x4000])=={0}
    struct.pack_into('<Q', data, 0x40+32, 0x584000)
    struct.pack_into('<Q', data, 0x40+40, 0x584000)
    struct.pack_into('<Q', data, 0x40+56+32, 0xec480+len(ro))
    struct.pack_into('<Q', data, 0x40+56+40, 0xec480+len(ro))
    data[CODE_VA+0x4000:CODE_VA+0x4000+len(code)] = code
    data[RO_VA+0x4000:RO_VA+0x4000+len(ro)] = ro
    for hva, entry in HOOKS:
        hoff = hva+0x4000
        assert data[hoff:hoff+6]==bytes.fromhex('554889e54157'), hex(hva)
        data[hoff:hoff+6] = jmp32(hva, entries[entry])+b'\x90'
    # reader match tail -> reader_entry (5B jmp over mov eax,[rbp-0x34])
    assert data[0x581258+0x4000:0x581258+0x4000+8].hex()=='8b45cc4c8b65b849'
    data[0x581258+0x4000:0x581258+0x4000+5] = jmp32(0x581258, entries['reader_entry'])
    geo = json.loads((SR1ENG/'atlas-v7/atlas_v7.json').read_text())['geo_patch']['serif']
    for idx, entry in geo.items():
        struct.pack_into('<7i', data, SERIF_GEO_VA+0x4000+int(idx)*28, *entry)
    print('serif geometry patched', len(geo))
    assert len(data)==7120924
    (ENG/'sr2-v2.prx').write_bytes(bytes(data))
    print('sr2-v2.prx', len(data), sha(bytes(data)))
    (PATCH/'v2_layout.json').write_text(json.dumps(
        {'code_len':len(code),'ro_len':len(ro),'layout':layout,
         'entries':entries}, indent=1))
    return entries

def fself():
    subprocess.run([sys.executable, str(SR1ENG/'patch/make_fself.py'),
                    str(ENG/'sr2-v2.prx'), str(ENG/'sr2-v2-signed.prx')],
                   check=True, capture_output=True, text=True)
    b = (ENG/'sr2-v2-signed.prx').read_bytes()
    assert b[:4]==bytes.fromhex('4f153d1d')
    print('sr2-v2-signed.prx', len(b), sha(b))
    return b

def strings_txt():
    en = (ROOT/'source/EN/STRINGS.TXT').read_bytes().split(b'\n')
    fa = (ROOT/'deliverables/FA/STRINGS.TXT').read_bytes().split(b'\n')
    assert len(en)==len(fa), (len(en),len(fa))
    out = list(en)
    for i in range(279,362):  # lines 280-362 tutorial/hints (1-based)
        out[i] = fa[i]
    return b'\n'.join(out)

def make_zip(signed):
    src=zipfile.ZipFile(ROOT/'sr1-sr2-fa-combined-v1.zip')
    skip={'2/TEX/FONT0.DDS','2/TEX/FONT0_OG.DDS'}
    zp=ROOT/'sr1-sr2-fa-combined-v2.zip'
    with zipfile.ZipFile(zp,'w',zipfile.ZIP_DEFLATED) as z:
        for info in src.infolist():
            if info.filename in skip: continue
            z.writestr(info.filename, signed if info.filename=='2/sr2.prx' else src.read(info.filename))
    z=zipfile.ZipFile(zp); assert z.testzip() is None
    assert all(src.read(n)==z.read(n) for n in src.namelist() if n.startswith('1/'))
    print(zp.name,len(z.namelist()),sha(zp.read_bytes()),'testzip OK, 1/ identical')
    return zp

if __name__=='__main__':
    build(); make_zip(fself())
