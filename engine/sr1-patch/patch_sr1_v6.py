#!/usr/bin/env python3
"""Patch sr1.prx v6: SIGSEGV fix + diagnostic ladder (diag-A/B/C/D, fix).

Same layout as v5:
  PH0 X: filesz/memsz 0x1aaba0 -> 0x1ac000; code cave VA 0x1aaba0..0x1ac000
  PH1 R: filesz/memsz 0x7e83c  -> 0x80000;  rodata cave VA 0x22a83c..0x22c000
  No flag changes, no RWX, no persistent .data/.bss (stack buffer, v4 logic).
  Hooks (6B jmp+nop): draw 0x1a9140, measure 0x1a8b30, lookup 0x1aa560.
Outputs ELF+fSELF per variant + full package zips (diag-A priority, fix).
"""
import struct, subprocess, hashlib, pathlib, zipfile, json, sys
ENG = pathlib.Path(__file__).resolve().parent.parent
PATCH = ENG / 'patch'
SRC = ENG / 'console/1/sr1.prx'
ORIG_SHA = '7adab3d939998dfd86e0243bb20c4cc539d653e55bdab911ba65daa8cb0cb7a9'
CODE_VA, CODE_END = 0x1aaba0, 0x1ac000
RO_VA, RO_END = 0x22a83c, 0x22c000
CODE_OFF = CODE_VA + 0x4000          # PH0 file_off 0x4000, VA 0
RO_OFF = RO_VA - 0x1ac000 + 0x1b0000  # PH1 file_off 0x1b0000, VA 0x1ac000
HOOKS = [(0x1a9140, 'blob_start'), (0x1a8b30, 'width_entry'),
         (0x1aa560, 'lookup_entry')]
ORIG = {'orig_draw6': 0x1a9146, 'orig_width6': 0x1a8b36,
        'orig_lookup6': 0x1aa566}

def sha(b): return hashlib.sha256(b).hexdigest()

VARIANTS = {  # name: (FA_DO_DRAW, FA_DO_WIDTH, FA_DO_LOOKUP)
    'v6-diag-A': (0, 0, 0),   # passthrough all (frame/trampoline/ABI test)
    'v6-diag-B': (1, 0, 0),   # only draw transforms
    'v6-diag-C': (0, 1, 0),   # only width transforms
    'v6-diag-D': (0, 0, 1),   # only lookup translates
    'v6-fix':    (1, 1, 1),   # full fix
}

def build_blob(variant):
    dd, dw, dl = VARIANTS[variant]
    subprocess.run(['gcc','-Os','-fPIC','-fno-plt','-fvisibility=hidden',
        '-fno-stack-protector','-fno-asynchronous-unwind-tables','-nostdlib',
        '-c','fa_hook3.c','-o','fa_hook3.o'], cwd=PATCH, check=True)
    subprocess.run(['gcc',f'-DFA_DO_DRAW={dd}',f'-DFA_DO_WIDTH={dw}',
        f'-DFA_DO_LOOKUP={dl}','-c','entry3.S','-o','entry3.o'],
        cwd=PATCH, check=True)
    subprocess.run(['ld','-r','entry3.o','fa_hook3.o','-o','blob3.o'],
                   cwd=PATCH, check=True)
    return (PATCH/'blob3.o').read_bytes()

def parse_elf(d):
    e_shoff, = struct.unpack_from('<Q', d, 0x28)
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', d, 0x3a)
    secs = []
    for i in range(e_shnum):
        name, typ, flags, addr, off, size, link, info, align, entsize = \
            struct.unpack_from('<IIQQQQIIQQ', d, e_shoff + i*e_shentsize)
        secs.append(dict(name=name, type=typ, flags=flags, addr=addr, off=off,
                         size=size, link=link, info=info))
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
                nm, info, other, shndx, val, size = struct.unpack_from(
                    '<IBBHQQ', d, s['off']+i*24)
                end = d.index(b'\0', strtab['off']+nm) if nm else strtab['off']
                syms.append(dict(name=d[strtab['off']+nm:end].decode(),
                                 shndx=shndx, val=val))
    return secs, syms

def make_parts(variant):
    d = build_blob(variant)
    secs, syms = parse_elf(d)
    by_name = {s['sname']: s for s in secs}
    assert by_name.get('.bss', {'size':0})['size'] == 0, 'writable state!'
    assert '.data' not in by_name or by_name['.data']['size'] == 0
    # code sections -> PH0 cave; every other alloc non-exec section -> PH1 cave
    code = bytearray(); ro = bytearray(); layout = {}
    for s in secs:
        if not (s['flags'] & 0x2) or s['size'] == 0:  # SHF_ALLOC
            continue
        if s['flags'] & 0x4:  # SHF_EXECINSTR
            layout[s['sname']] = CODE_VA + len(code)
            code += d[s['off']:s['off']+s['size']]
        else:
            assert not (s['flags'] & 0x1), f"writable section {s['sname']}"
            layout[s['sname']] = RO_VA + len(ro)
            ro += d[s['off']:s['off']+s['size']]
    assert len(code) <= CODE_END - CODE_VA, len(code)
    assert len(ro) <= RO_END - RO_VA, len(ro)
    def sym_va(sym):
        if sym['name'] in ORIG: return ORIG[sym['name']]
        sec = secs[sym['shndx']]
        return layout[sec['sname']] + sym['val']
    # apply relocations into whichever part holds the target section
    for s in secs:
        if s['type'] != 4: continue
        target = secs[s['info']]
        tva = layout[target['sname']]
        buf, base = (code, CODE_VA) if CODE_VA <= tva < CODE_END else (ro, RO_VA)
        for i in range(s['size']//24):
            off, info, add = struct.unpack_from('<QQq', d, s['off']+i*24)
            sym = syms[info >> 32]
            place_va = tva + off
            struct.pack_into('<i', buf, tva - base + off,
                             sym_va(sym) + add - place_va)
    entries = {sym['name']: sym_va(sym) for sym in syms
               if sym['name'] in ('blob_start','width_entry','lookup_entry',
                                  'fa_transform','hook_lookup_cp')}
    return bytes(code), bytes(ro), layout, entries

def jmp32(src, dst):
    return b'\xe9' + struct.pack('<i', dst - (src + 5))

def base_patch():
    data = bytearray(SRC.read_bytes())
    assert len(data) == 2490948 and sha(data) == ORIG_SHA
    ph = [struct.unpack_from('<IIQQQQQQ', data, 0x40 + i*56) for i in range(14)]
    assert ph[0][:6] == (1, 1, 0x4000, 0, 0, 0x1aaba0) and ph[0][6] == 0x1aaba0
    assert ph[1][:6] == (1, 4, 0x1b0000, 0x1ac000, 0x1ac000, 0x7e83c) \
        and ph[1][6] == 0x7e83c
    assert set(data[CODE_OFF:CODE_OFF + (CODE_END-CODE_VA)]) == {0}
    assert set(data[RO_OFF:RO_OFF + (RO_END-RO_VA)]) == {0}
    struct.pack_into('<Q', data, 0x40 + 32, 0x1ac000)        # PH0 filesz
    struct.pack_into('<Q', data, 0x40 + 40, 0x1ac000)        # PH0 memsz
    struct.pack_into('<Q', data, 0x40 + 56 + 32, 0x80000)    # PH1 filesz
    struct.pack_into('<Q', data, 0x40 + 56 + 40, 0x80000)    # PH1 memsz
    return data

def build_variant(variant):
    code, ro, layout, entries = make_parts(variant)
    print(variant, 'code bytes', len(code), 'rodata bytes', len(ro),
          'layout', {k: hex(v) for k, v in layout.items()},
          'entries', {k: hex(v) for k, v in entries.items()})
    data = base_patch()
    data[CODE_OFF:CODE_OFF+len(code)] = code
    data[RO_OFF:RO_OFF+len(ro)] = ro
    for hva, entry in HOOKS:
        hoff = hva + 0x4000
        assert data[hoff:hoff+6] == bytes.fromhex('554889e54157'), hex(hva)
        data[hoff:hoff+6] = jmp32(hva, entries[entry]) + b'\x90'
    assert len(data) == 2490948
    name = f'sr1-{variant}.prx'
    (ENG/name).write_bytes(data)
    print(name, len(data), sha(bytes(data)))
    return {'code_len': len(code), 'ro_len': len(ro),
            'layout': layout, 'entries': entries}

def build_all():
    layouts = {v: build_variant(v) for v in VARIANTS}
    (PATCH/'v6_layout.json').write_text(json.dumps(layouts, indent=1))
    return layouts

def byte_diff_check(variant='v6-fix'):
    orig = SRC.read_bytes(); new = (ENG/f'sr1-{variant}.prx').read_bytes()
    assert len(orig) == len(new) == 2490948
    allowed = [(0x40+32, 0x40+48), (0x40+56+32, 0x40+56+48),
               (CODE_OFF, CODE_OFF + (CODE_END-CODE_VA)),
               (RO_OFF, RO_OFF + (RO_END-RO_VA))]
    allowed += [(h+0x4000, h+0x4000+6) for h, _ in HOOKS]
    bad = [i for i in range(len(orig)) if orig[i] != new[i]
           and not any(a <= i < b for a, b in allowed)]
    assert not bad, [hex(i) for i in bad[:20]]
    ndiff = sum(1 for i in range(len(orig)) if orig[i] != new[i])
    # padding beyond filesz: PH0 ends at PH1 file start, PH1 at PH3 file
    # start -> no inter-segment file gap exists; caves are inside filesz now.
    print(variant, 'byte-diff OK: differing bytes', ndiff, 'all inside allowed ranges;',
          'no file gap beyond PH0/PH1 filesz')

def fself(inp, outp):
    subprocess.run([sys.executable, str(PATCH/'make_fself.py'),
                    str(ENG/inp), str(ENG/outp)], check=True,
                   capture_output=True, text=True)
    b = (ENG/outp).read_bytes()
    assert b[:4] == bytes.fromhex('4f153d1d'), b[:4].hex()
    key_type, = struct.unpack_from('<I', b, 8)
    assert key_type == 0x101, hex(key_type)
    num, flags = struct.unpack_from('<HH', b, 24)
    # verify embedded ELF header + segment payloads equal the input ELF
    elf = (ENG/inp).read_bytes()
    phnum, = struct.unpack_from('<H', elf, 0x38)
    entries = [struct.unpack_from('<4Q', b, 32 + i*32) for i in range(num)]
    checked = 0
    for props, off, fsz, msz in entries:
        if not (props >> 11) & 1:  # has_blocks => data entry
            continue
        seg = (props >> 20) & 0xFFFF
        t, fl, soff, va, pa, sfsz, smsz, al = struct.unpack_from(
            '<IIQQQQQQ', elf, 0x40 + seg*56)
        assert fsz == sfsz and b[off:off+fsz] == elf[soff:soff+sfsz], seg
        checked += 1
    print(outp, len(b), sha(b), 'entries', num, 'segments verified', checked)
    return b

def rebuild_zip(variant):
    zin = zipfile.ZipFile(ENG/'sr1-fa-full-package-v5.zip')
    items = [(n, zin.read(n)) for n in zin.namelist()]; zin.close()
    assert len(items) == 390
    prx = (ENG/f'sr1-{variant}-signed.prx').read_bytes()
    zp = ENG/f'sr1-fa-full-package-{variant}.zip'
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, d in items:
            z.writestr(n, prx if n == '1/sr1.prx' else d)
    z = zipfile.ZipFile(zp)
    assert z.testzip() is None and len(z.namelist()) == 390
    assert z.read('1/sr1.prx') == prx
    for n, d in items:
        if n != '1/sr1.prx': assert z.read(n) == d, n
    print(zp.name, zp.stat().st_size, sha(zp.read_bytes()),
          'entries 390 testzip OK fonts/text unchanged')

if __name__ == '__main__':
    build_all()
    for v in VARIANTS:
        byte_diff_check(v)
        fself(f'sr1-{v}.prx', f'sr1-{v}-signed.prx')
        rebuild_zip(v)
