#!/usr/bin/env python3
"""Patch sr1.prx v8: v7 atlasTTF + exact subtitle centering (layout hook).

Same safe layout as v6: PH0 X code cave, PH1 R rodata cave, no flag
changes, no RWX, no persistent state (stack buffer).
Variants:
  v7-diag-noop          passthrough transform/lookup, new epilogue
  v7-align-fix          transform + borrowed-code lookup (v6 atlas)
  v7-align-fix-atlasTTF transform + clean-atlas lookup_full; geometry
                        entries patched in PH1 (serif page1 pool + menu
                        pool), overflow menu quads in PH1 cave; new
                        FONT0/FONT2 DDS, original FONT1.
Hooks (6B jmp+nop): draw 0x1a9140, measure 0x1a8b30, lookup 0x1aa560.
"""
import struct, subprocess, hashlib, pathlib, zipfile, json, sys, re
ENG = pathlib.Path(__file__).resolve().parent.parent
PATCH = ENG / 'patch'
SRC = ENG / 'console/1/sr1.prx'
ORIG_SHA = '7adab3d939998dfd86e0243bb20c4cc539d653e55bdab911ba65daa8cb0cb7a9'
CODE_VA, CODE_END = 0x1aaba0, 0x1ac000
RO_VA, RO_END = 0x22a83c, 0x22c000
CODE_OFF = CODE_VA + 0x4000
RO_OFF = RO_VA + 0x4000
HOOKS = [(0x1a9140, 'blob_start'), (0x1a8b30, 'width_entry'), (0x1a9aa0, 'layout_entry'),
         (0x1aa560, 'lookup_entry')]
ORIG = {'orig_draw6': 0x1a9146, 'orig_width6': 0x1a8b36,
        'orig_lookup6': 0x1aa566, 'orig_layout6': 0x1a9aa6}
MENU_GEO_VA = 0x227450
SERIF_GEO_VA = 0x1e1180

def sha(b): return hashlib.sha256(b).hexdigest()
VARIANTS = {'v22-settings-orig-menu': 2}

def build_blob(mode):
    subprocess.run(['gcc', '-Os', '-fPIC', '-fno-plt', '-fvisibility=hidden',
        '-fno-stack-protector', '-fno-builtin', '-fno-asynchronous-unwind-tables', '-nostdlib',
        f'-DFA_MODE={mode}', '-c', 'fa_hook4.c', '-o', 'fa_hook4.o'],
        cwd=PATCH, check=True)
    subprocess.run(['gcc', f'-DFA_MODE={mode}', '-c', 'entry4.S',
                    '-o', 'entry4.o'], cwd=PATCH, check=True)
    subprocess.run(['ld', '-r', 'entry4.o', 'fa_hook4.o', '-o', 'blob4.o'],
                   cwd=PATCH, check=True)
    return (PATCH / 'blob4.o').read_bytes()

def parse_elf(d):
    e_shoff, = struct.unpack_from('<Q', d, 0x28)
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', d, 0x3a)
    secs = []
    for i in range(e_shnum):
        name, typ, flags, addr, off, size, link, info, align, entsize = \
            struct.unpack_from('<IIQQQQIIQQ', d, e_shoff + i * e_shentsize)
        secs.append(dict(name=name, type=typ, flags=flags, addr=addr, off=off,
                         size=size, link=link, info=info))
    shstr = secs[e_shstrndx]
    def sname(n):
        end = d.index(b'\0', shstr['off'] + n)
        return d[shstr['off'] + n:end].decode()
    for s in secs: s['sname'] = sname(s['name'])
    syms = []
    for s in secs:
        if s['sname'] == '.symtab':
            strtab = secs[s['link']]
            for i in range(s['size'] // 24):
                nm, info, other, shndx, val, size = struct.unpack_from(
                    '<IBBHQQ', d, s['off'] + i * 24)
                end = d.index(b'\0', strtab['off'] + nm) if nm else strtab['off']
                syms.append(dict(name=d[strtab['off'] + nm:end].decode(),
                                 shndx=shndx, val=val))
    return secs, syms

def make_parts(mode):
    d = build_blob(mode)
    secs, syms = parse_elf(d)
    by_name = {s['sname']: s for s in secs}
    assert by_name.get('.bss', {'size': 0})['size'] == 0, 'writable state!'
    assert '.data' not in by_name or by_name['.data']['size'] == 0
    cave_sym = next((s for s in syms if s['name'] == 'MENU_CAVE_QUADS'), None)
    code = bytearray(); ro = bytearray(); layout = {}
    for s in secs:
        if not (s['flags'] & 0x2) or s['size'] == 0:
            continue
        if s['flags'] & 0x4:
            layout[s['sname']] = CODE_VA + len(code)
            code += d[s['off']:s['off'] + s['size']]
        else:
            assert not (s['flags'] & 0x1), f"writable section {s['sname']}"
            if cave_sym and secs[cave_sym['shndx']] is s:
                # MENU_CAVE_QUADS VA must be MENU_GEO_VA + 28*k exactly
                cur = RO_VA + len(ro) + cave_sym['val']
                pad = (MENU_GEO_VA - cur) % 28
                ro += b'\0' * pad
                print('cave quad alignment pad', pad)
            layout[s['sname']] = RO_VA + len(ro)
            ro += d[s['off']:s['off'] + s['size']]
    assert len(code) <= CODE_END - CODE_VA, len(code)
    assert len(ro) <= RO_END - RO_VA, len(ro)
    def sym_va(sym):
        if sym['name'] in ORIG: return ORIG[sym['name']]
        sec = secs[sym['shndx']]
        return layout[sec['sname']] + sym['val']
    for s in secs:
        if s['type'] != 4: continue
        target = secs[s['info']]
        tva = layout[target['sname']]
        buf, base = (code, CODE_VA) if CODE_VA <= tva < CODE_END else (ro, RO_VA)
        for i in range(s['size'] // 24):
            off, info, add = struct.unpack_from('<QQq', d, s['off'] + i * 24)
            sym = syms[info >> 32]
            struct.pack_into('<i', buf, tva - base + off,
                             sym_va(sym) + add - (tva + off))
    entries = {sym['name']: sym_va(sym) for sym in syms
               if sym['name'] in ('blob_start', 'width_entry', 'lookup_entry',
                                  'fa_transform', 'hook_lookup_cp',
                                  'hook_lookup_full', 'MENU_CAVE_QUADS', 'layout_entry', 'tramp_layout', 'fa_layout')}
    if cave_sym:
        assert (entries['MENU_CAVE_QUADS'] - MENU_GEO_VA) % 28 == 0
        print('menu cave quad index base',
              (entries['MENU_CAVE_QUADS'] - MENU_GEO_VA) // 28)
    return bytes(code), bytes(ro), layout, entries

def jmp32(src, dst):
    return b'\xe9' + struct.pack('<i', dst - (src + 5))

def base_patch():
    data = bytearray(SRC.read_bytes())
    assert len(data) == 2490948 and sha(data) == ORIG_SHA
    ph = [struct.unpack_from('<IIQQQQQQ', data, 0x40 + i * 56) for i in range(14)]
    assert ph[0][:6] == (1, 1, 0x4000, 0, 0, 0x1aaba0) and ph[0][6] == 0x1aaba0
    assert ph[1][:6] == (1, 4, 0x1b0000, 0x1ac000, 0x1ac000, 0x7e83c) \
        and ph[1][6] == 0x7e83c
    assert set(data[CODE_OFF:CODE_OFF + (CODE_END - CODE_VA)]) == {0}
    assert set(data[RO_OFF:RO_OFF + (RO_END - RO_VA)]) == {0}
    struct.pack_into('<Q', data, 0x40 + 32, 0x1ac000)
    struct.pack_into('<Q', data, 0x40 + 40, 0x1ac000)
    struct.pack_into('<Q', data, 0x40 + 56 + 32, 0x80000)
    struct.pack_into('<Q', data, 0x40 + 56 + 40, 0x80000)
    return data

def build_variant(variant):
    mode = VARIANTS[variant]
    code, ro, layout, entries = make_parts(mode)
    print(variant, 'code', len(code), 'rodata', len(ro),
          'entries', {k: hex(v) for k, v in entries.items()})
    data = base_patch()
    data[CODE_OFF:CODE_OFF + len(code)] = code
    data[RO_OFF:RO_OFF + len(ro)] = ro
    for hva, entry in HOOKS:
        hoff = hva + 0x4000
        assert data[hoff:hoff + 6] == bytes.fromhex('554889e54157'), hex(hva)
        data[hoff:hoff + 6] = jmp32(hva, entries[entry]) + b'\x90'
    # v11/v12: force menu class 15 -> serif class 1 in draw/measure/
    # layout/draw2, so settings use subtitle atlas FONT2 (page1,
    # texture index 2) instead of OG slot (texture index 15).
    # v15: draw/measure class immediate stays 15 (menu/OG path for
    # settings flag 0x42 in host menu mode); layout/draw2 stay forced 1.
    for va, old in [(0x1a9b53,'b90f000000'),(0x1a968d,'b90f000000')]:
        off=va+0x4000; ob=bytes.fromhex(old)
        assert data[off:off+len(ob)]==ob, hex(va)
        data[off+len(ob)-4]=1
    if mode == 2:
        geo = json.loads((ENG / 'atlas-v7/atlas_v7.json').read_text())['geo_patch']
        for base, key in [(SERIF_GEO_VA, 'serif')]:  # v22: menu geometry stays original
            for idx, entry in geo[key].items():
                off = base + 0x4000 + int(idx) * 28
                struct.pack_into('<7i', data, off, *entry)
        print('geometry patched: serif', len(geo['serif']),
              'menu', len(geo['menu']))
    assert len(data) == 2490948
    name = f'sr1-{variant}.prx'
    (ENG / name).write_bytes(data)
    print(name, len(data), sha(bytes(data)))
    return {'code_len': len(code), 'ro_len': len(ro),
            'layout': layout, 'entries': entries}

def fself(inp, outp):
    subprocess.run([sys.executable, str(PATCH / 'make_fself.py'),
                    str(ENG / inp), str(ENG / outp)], check=True,
                   capture_output=True, text=True)
    b = (ENG / outp).read_bytes()
    assert b[:4] == bytes.fromhex('4f153d1d')
    key_type, = struct.unpack_from('<I', b, 8)
    assert key_type == 0x101, hex(key_type)
    num, flags = struct.unpack_from('<HH', b, 24)
    elf = (ENG / inp).read_bytes()
    entries = [struct.unpack_from('<4Q', b, 32 + i * 32) for i in range(num)]
    checked = 0
    for props, off, fsz, msz in entries:
        if not (props >> 11) & 1: continue
        seg = (props >> 20) & 0xFFFF
        t, fl, soff, va, pa, sfsz, smsz, al = struct.unpack_from(
            '<IIQQQQQQ', elf, 0x40 + seg * 56)
        assert fsz == sfsz and b[off:off + fsz] == elf[soff:soff + sfsz], seg
        checked += 1
    print(outp, len(b), sha(b), 'entries', num, 'segments verified', checked)

def joined_kv(data):
    bom = data.startswith(b'\xef\xbb\xbf')
    text = data.decode('utf-8-sig')
    lines = text.replace('\r\n', '\n').split('\n')
    out = []
    for l in lines:
        if re.match(r'^[A-Z][A-Z0-9_]*=', l) or not out:
            out.append(l)
        elif l:
            out[-1] += ' ' + l
    res = '\r\n'.join(out).encode('utf-8')
    return (b'\xef\xbb\xbf' + res) if bom else res

def rebuild_zip(variant):
    zin = zipfile.ZipFile(ENG / 'sr1-fa-dialogue-fa-tutorial-en-menu-v21b.zip')
    items = [(n, zin.read(n)) for n in zin.namelist()]; zin.close()
    assert len(items) == 391
    prx = (ENG / f'sr1-{variant}-signed.prx').read_bytes()
    repl = {'1/sr1.prx': prx, '1/TEX/FONT0.DDS': (ENG.parent/'fonts/FONT0.DDS').read_bytes(), '1/TEX/FONT0_OG.DDS': pathlib.Path.home().joinpath('workspace/user/files/FONT0_OG_0_6bi6.DDS').read_bytes()}
    zp = ENG / 'sr1-fa-dialogue-fa-tutorial-orig-menu-v22.zip'
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, d in items:
            z.writestr(n, repl.get(n, d))
    z = zipfile.ZipFile(zp)
    assert z.testzip() is None and len(z.namelist()) == 391
    for n, d in items:
        assert z.read(n) == repl.get(n, d), n
    print(zp.name, zp.stat().st_size, sha(zp.read_bytes()),
          'entries 391 testzip OK')

if __name__ == '__main__':
    layouts = {v: build_variant(v) for v in VARIANTS}
    (PATCH / 'v22_layout.json').write_text(json.dumps(layouts, indent=1))
    for v in VARIANTS:
        fself(f'sr1-{v}.prx', f'sr1-{v}-signed.prx')
        rebuild_zip(v)
