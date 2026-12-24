#!/usr/bin/env python3
"""Patch sr1.prx v2: stateless shaping/RTL hook.

Root-cause notes (error 46): builds 2/3 wrote code/rodata/state into
file padding BEYOND p_filesz/p_memsz of the X/R/RW segments (build 3
with headers untouched). Those bytes are not part of any segment: a
loader either rejects nonzero segment padding (auth) or zero-fills it.
Build 1, which extended only the code segment filesz/memsz to the page
end and kept everything inside it, got past that check and failed only
the R+X flag check at :2850.
V2 therefore mirrors build 1 exactly, minus the flag change:
  - seg0 (X-only, flags unchanged) filesz/memsz 0x1aaba0 -> 0x1ac000
  - code+rodata inside that cave; NO writable state (stack buffer)
  - hooks: draw 0x1a9140, width 0x1a8b30, lookup 0x1aa560 (6B each)
  - no other header/content change; no nonzero padding beyond filesz
"""
import struct, subprocess, hashlib, pathlib, sys, zipfile, shutil
ENG = pathlib.Path(__file__).resolve().parent.parent
PATCH = ENG / 'patch'
SRC = ENG / 'console/1/sr1.prx'
CAVE_VA = 0x1aaba0
CAVE_SIZE = 0x1ac000 - CAVE_VA
HOOKS = [(0x1a9140, 'blob_start'), (0x1a8b30, 'width_entry'),
         (0x1aa560, 'lookup_entry')]
ORIG = {'orig_draw6': 0x1a9146, 'orig_width6': 0x1a8b36,
        'orig_lookup6': 0x1aa566}

def build_blob():
    subprocess.run(['gcc','-Os','-fPIC','-fno-plt','-fvisibility=hidden',
        '-fno-stack-protector','-fno-asynchronous-unwind-tables','-nostdlib',
        '-c','fa_hook2.c','-o','fa_hook2.o'], cwd=PATCH, check=True)
    subprocess.run(['gcc','-c','entry2.S','-o','entry2.o'], cwd=PATCH, check=True)
    subprocess.run(['ld','-r','entry2.o','fa_hook2.o','-o','blob2.o'],
                   cwd=PATCH, check=True)
    return (PATCH/'blob2.o').read_bytes()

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

def make_blob():
    d = build_blob()
    secs, syms = parse_elf(d)
    by_name = {s['sname']: s for s in secs}
    assert by_name.get('.bss', {'size':0})['size'] == 0, 'writable state!'
    assert '.data' not in by_name or by_name['.data']['size'] == 0
    parts = bytearray(); layout = {}; va = CAVE_VA
    for name in ('.text.entry', '.text', '.rodata'):
        if name not in by_name: continue
        s = by_name[name]
        layout[name] = va
        parts += d[s['off']:s['off']+s['size']]
        va += s['size']
    assert len(parts) <= CAVE_SIZE, len(parts)
    def sym_va(sym):
        if sym['name'] in ORIG: return ORIG[sym['name']]
        sec = secs[sym['shndx']]
        return layout[sec['sname']] + sym['val']
    for s in secs:
        if s['type'] != 4: continue
        target = secs[s['info']]
        toff = layout[target['sname']] - CAVE_VA
        for i in range(s['size']//24):
            off, info, add = struct.unpack_from('<QQq', d, s['off']+i*24)
            sym = syms[info >> 32]
            place_va = layout[target['sname']] + off
            struct.pack_into('<i', parts, toff+off,
                             sym_va(sym) + add - place_va)
    entries = {}
    for sym in syms:
        if sym['name'] in ('blob_start','width_entry','lookup_entry',
                           'fa_transform','hook_lookup_cp'):
            entries[sym['name']] = sym_va(sym)
    return bytes(parts), layout, entries

def jmp32(src, dst):
    return b'\xe9' + struct.pack('<i', dst - (src + 5))

def patch(noop=False):
    data = bytearray(SRC.read_bytes())
    assert hashlib.sha256(data).hexdigest() == \
        '7adab3d939998dfd86e0243bb20c4cc539d653e55bdab911ba65daa8cb0cb7a9'
    # seg0 phdr at 0x40: type,flags,offset,vaddr,paddr,filesz,memsz,align
    t, fl, off, va, pa, fsz, msz, al = struct.unpack_from('<IIQQQQQQ', data, 0x40)
    assert (t, fl, off, va, fsz, msz) == (1, 1, 0x4000, 0, 0x1aaba0, 0x1aaba0)
    cave_off = CAVE_VA + 0x4000
    assert set(data[cave_off:cave_off+CAVE_SIZE]) == {0}
    # extend seg0 filesz/memsz to page end; flags stay X-only (1)
    struct.pack_into('<Q', data, 0x40+32, 0x1ac000)  # p_filesz
    struct.pack_into('<Q', data, 0x40+40, 0x1ac000)  # p_memsz
    if noop:
        out = ENG / 'sr1-noop2.prx'
    else:
        blob, layout, entries = make_blob()
        data[cave_off:cave_off+len(blob)] = blob
        for hva, entry in HOOKS:
            hoff = hva + 0x4000
            assert data[hoff:hoff+6] == bytes.fromhex('554889e54157'), hex(hva)
            data[hoff:hoff+6] = jmp32(hva, entries[entry]) + b'\x90'
        out = ENG / 'sr1-fa.prx'
        print('blob bytes', len(blob), 'layout', {k: hex(v) for k, v in layout.items()},
              'entries', {k: hex(v) for k, v in entries.items()})
    out.write_bytes(data)
    print(out.name, len(data), hashlib.sha256(data).hexdigest())
    return out

def rebuild_zip():
    zp = ENG / 'sr1-fa-full-package.zip'
    zin = zipfile.ZipFile(zp)
    items = [(n, zin.read(n)) for n in zin.namelist()]
    zin.close()
    prx = (ENG / 'sr1-fa.prx').read_bytes()
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, d in items:
            z.writestr(n, prx if n == '1/sr1.prx' else d)
    print('zip entries', len(items), hashlib.sha256(zp.read_bytes()).hexdigest())

if __name__ == '__main__':
    patch()
    patch(noop=True)
    rebuild_zip()
