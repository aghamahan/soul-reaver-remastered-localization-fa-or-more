#!/usr/bin/env python3
"""Patch sr1.prx: inject Persian shaping/RTL hook into code-segment padding.

Layout: code in padding of the original X segment (VA 0x1aaba0..0x1ac000),
.rodata in padding of the R segment (VA 0x22a83c..0x22c000), .bss state in
padding of the RW segment (VA 0x22c3f8..0x230000). Segment flags stay
exactly as the original (X / R / RW); only p_filesz/p_memsz grow over
zero padding. The PS5 loader rejects R+X/RWX segments in native prx.
Hooks: next-char 0x1a8d20 -> cave+0, glyph lookup 0x1aa560 -> cave+5.
"""
import struct, subprocess, hashlib, pathlib, sys

ENG = pathlib.Path(__file__).resolve().parent.parent
PATCH = ENG / 'patch'
SRC = ENG / 'console/1/sr1.prx'
CAVE_VA = 0x1aaba0
CAVE_SIZE = 0x1ac000 - CAVE_VA
RODATA_VA = 0x22a83c
RODATA_SIZE = 0x22c000 - RODATA_VA
STATE_VA = 0x22c3f8
STATE_SIZE = 0x230000 - STATE_VA
NEXT_VA, LOOKUP_VA = 0x1a8d20, 0x1aa560

def build_blob():
    subprocess.run(['gcc','-Os','-fPIC','-fno-plt','-fvisibility=hidden',
        '-fno-stack-protector','-fno-asynchronous-unwind-tables','-nostdlib',
        f'-DCAVE_VA={CAVE_VA:#x}','-DBASE_OFF=0x1d1',
        f'-DTRAMP_NEXT_VA={CAVE_VA+0x1d:#x}',
        '-c','fa_hook.c','-o','fa_hook.o'], cwd=PATCH, check=True)
    subprocess.run(['gcc','-c','entry.S','-o','entry.o'], cwd=PATCH, check=True)
    subprocess.run(['ld','-r','entry.o','fa_hook.o','-o','blob.o'],
                   cwd=PATCH, check=True)
    return (PATCH/'blob.o').read_bytes()

def parse_elf(d):
    e_shoff, = struct.unpack_from('<Q', d, 0x28)
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', d, 0x3a)
    secs = []
    for i in range(e_shnum):
        name, typ, flags, addr, off, size, link, info, align, entsize = \
            struct.unpack_from('<IIQQQQIIQQ', d, e_shoff + i*e_shentsize)
        secs.append(dict(name=name, type=typ, flags=flags, addr=addr, off=off,
                         size=size, link=link, info=info, align=align,
                         entsize=entsize))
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
    # section -> (VA, bytearray) in its own segment padding
    parts = {}
    layout = {}
    va = CAVE_VA
    for name in ('.text.entry', '.text'):
        s = by_name[name]
        layout[name] = va
        parts.setdefault('code', bytearray())
        parts['code'] += d[s['off']:s['off']+s['size']]
        va += s['size']
    assert len(parts['code']) <= CAVE_SIZE, len(parts['code'])
    s = by_name['.rodata']
    layout['.rodata'] = RODATA_VA
    parts['rodata'] = bytearray(d[s['off']:s['off']+s['size']])
    assert len(parts['rodata']) <= RODATA_SIZE, len(parts['rodata'])
    layout['.bss'] = STATE_VA
    parts['state'] = bytearray(by_name['.bss']['size'])
    assert len(parts['state']) <= STATE_SIZE, len(parts['state'])
    part_of = {'.text.entry':'code', '.text':'code',
               '.rodata':'rodata', '.bss':'state'}
    def sym_va(sym):
        if sym['name'] == 'orig_next6': return NEXT_VA + 6
        if sym['name'] == 'orig_lookup6': return LOOKUP_VA + 6
        sec = secs[sym['shndx']]
        return layout[sec['sname']] + sym['val']
    for s in secs:
        if s['type'] != 4:  # RELA
            continue
        target = secs[s['info']]
        tpart = parts[part_of[target['sname']]]
        toff = layout[target['sname']] - layout[
            '.text.entry' if part_of[target['sname']] == 'code'
            else target['sname']]
        for i in range(s['size']//24):
            off, info, add = struct.unpack_from('<QQq', d, s['off']+i*24)
            sym = syms[info >> 32]
            place_va = layout[target['sname']] + off
            val = sym_va(sym) + add - place_va
            struct.pack_into('<i', tpart, toff+off, val)
    return {k: bytes(v) for k, v in parts.items()}, layout

def jmp32(src_va, dst_va):
    return b'\xe9' + struct.pack('<i', dst_va - (src_va + 5))

def patch(noop=False):
    data = bytearray(SRC.read_bytes())
    assert hashlib.sha256(data).hexdigest() == \
        '7adab3d939998dfd86e0243bb20c4cc539d653e55bdab911ba65daa8cb0cb7a9'
    # Do NOT touch any program header. Extending p_filesz/p_memsz over the
    # padding (even with original flags) made the PS5 loader fail with
    # self_load_shared_object:2758 error 46 (SELF auth / segment check),
    # after the earlier RWX build failed the R+X check at :2850.
    # The cave/rodata/state all sit in the last mapped page of their
    # segment (page-rounded mapping covers the zero padding up to the
    # next segment VA), so no header change is needed.
    cave_off = CAVE_VA + 0x4000
    assert set(data[cave_off:cave_off+CAVE_SIZE]) == {0}
    assert set(data[0x22e83c:0x230000]) == {0}
    assert set(data[0x2303f8:0x234000]) == {0}
    if noop:
        data[cave_off] = 0x90  # one harmless byte in the new cave
        out = ENG / 'sr1-noop.prx'
    else:
        parts, layout = make_blob()
        data[cave_off:cave_off+len(parts['code'])] = parts['code']
        data[0x22e83c:0x22e83c+len(parts['rodata'])] = parts['rodata']
        data[0x2303f8:0x2303f8+len(parts['state'])] = parts['state']
        blob = parts['code']
        # hook next-char -> cave+0, lookup -> cave+5 (6-byte prologues)
        for va, dst in ((NEXT_VA, CAVE_VA), (LOOKUP_VA, CAVE_VA+5)):
            off = va + 0x4000
            assert data[off:off+6] == bytes.fromhex('554889e54157'), hex(va)
            data[off:off+6] = jmp32(va, dst) + b'\x90'
        out = ENG / 'sr1-fa.prx'
        print('part bytes', {k: len(v) for k, v in parts.items()}, 'layout', layout)
    out.write_bytes(data)
    print(out, len(data), hashlib.sha256(data).hexdigest())
    return out

if __name__ == '__main__':
    patch(noop='--noop' in sys.argv)
    if '--noop' not in sys.argv:
        patch(noop=True)
