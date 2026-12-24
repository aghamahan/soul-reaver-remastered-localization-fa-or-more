#!/usr/bin/env python3
"""Build clean Vazirmatn-Regular atlases for v7 atlasTTF variant.

Serif Persian forms -> FONT2 (page 1), geometry entries reused from the
original page-1 quad pool. Menu Persian + ASCII + (c) -> FONT0 (page 0),
geometry entries reused from the menu quad pool, overflow quads go to the
PH1 cave (emitted as a C array). No merged Persian forms: every distinct
positional form gets its own glyph. Advance from the TTF (PIL/raqm shaped
length), UV/w/h/xoff/yoff in the engine's virtual 256x256 space
(DDS px = virtual * 8).
"""
import json, pathlib, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
ENG = pathlib.Path(__file__).resolve().parent.parent
SR1 = ENG.parent
sys.path.insert(0, str(SR1 / 'font-tool'))
import srfont as sf

TTF = SR1 / 'fonts-src/Vazirmatn-Regular.ttf'
OUT = ENG / 'atlas-v7'; OUT.mkdir(exist_ok=True)
ZWJ = '\u200d'
LETTERS = [1570,1575,1571,1573,1576,1662,1578,1579,1580,1670,1581,1582,1583,
           1584,1585,1586,1688,1587,1588,1589,1590,1591,1592,1593,1594,1601,
           1602,1705,1711,1604,1605,1606,1608,1572,1607,1740,1574,1577,1609,1569]
DUAL = {1576,1662,1578,1579,1580,1670,1581,1582,1587,1588,1589,1590,1591,
        1592,1593,1594,1601,1602,1705,1711,1604,1605,1606,1607,1740,1574}
# form order in fa_hook: 0 iso, 1 initial, 2 medial, 3 final
def context(cp, form):
    ch = chr(cp)
    return {0: ch, 1: ch + ZWJ, 2: ZWJ + ch + ZWJ, 3: ZWJ + ch}[form]

# distinct forms: dual letters 4, right-joiners iso+final; + ligature لا
forms = []          # (pua_index, label, text)
for li, cp in enumerate(LETTERS):
    for form in range(4):
        if cp not in DUAL and form in (1, 2):
            continue
        forms.append((li * 4 + form, f'{chr(cp)}:{form}', context(cp, form)))
forms.append((len(LETTERS) * 4, 'لا:lig', 'لا'))
print('distinct Persian forms', len(forms))

def render_glyph(font, text):
    """Return (alpha np array, advance_px, left_px, top_from_baseline_px)."""
    asc, desc = font.getmetrics()
    W = int(font.getlength(text)) + 80
    img = Image.new('L', (W + 80, asc + desc + 80), 0)
    d = ImageDraw.Draw(img)
    d.text((40, 40), text, font=font, fill=255)   # anchor la: baseline at 40+asc
    a = np.asarray(img)
    ys, xs = np.nonzero(a > 8)
    adv = font.getlength(text)
    if len(xs) == 0:
        return np.zeros((1, 1), np.uint8), adv, 0, 0
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    return a[y0:y1, x0:x1].copy(), adv, int(x0 - 40), int(y0 - 40 - asc)

def pack(items, size):
    """items: list of dicts with text. Shelf-pack in virtual 256x256.
    Returns atlas alpha (2048x2048) and fills u,v,w,h,adv,xoff,yoff (virtual)."""
    font = ImageFont.truetype(str(TTF), size)
    atlas = np.zeros((2048, 2048), np.uint8)
    x = y = 0; row_h = 0
    for it in items:
        alpha, adv_px, left_px, top_px = render_glyph(font, it['text'])
        # supersample already at DDS resolution; trim to virtual grid
        w = max(1, int(np.ceil(alpha.shape[1] / 8)))
        h = max(1, int(np.ceil(alpha.shape[0] / 8)))
        if x + w + 1 > 256:
            x = 0; y += row_h + 1; row_h = 0
        assert y + h + 1 <= 256, f"atlas overflow at {it['label']} y={y} h={h}"
        it.update(u=x, v=y, w=w, h=h,
                  adv=max(1, int(round(adv_px / 8))),
                  xoff=int(round(left_px / 8)),
                  yoff=int(round(top_px / 8)))
        atlas[y*8:y*8+alpha.shape[0], x*8:x*8+alpha.shape[1]] = np.maximum(
            atlas[y*8:y*8+alpha.shape[0], x*8:x*8+alpha.shape[1]], alpha)
        x += w + 1; row_h = max(row_h, h)
    print(f'pack size={size} glyphs={len(items)} used virtual height={y+row_h}/256')
    return atlas

def write_dds(template_name, alpha, out_name):
    tpl = (SR1 / 'fonts' / template_name).read_bytes()
    info = sf.parse_dds(tpl)
    assert info['width'] == 2048 and info['height'] == 2048
    out = bytearray(tpl[:info['header']])
    img = Image.fromarray(alpha)
    for mip in range(info['mips']):
        mw, mh = info['offsets'][mip][2], info['offsets'][mip][3]
        a = np.asarray(img.resize((mw, mh), Image.LANCZOS)) if mip else alpha
        rgba = np.zeros((mh, mw, 4), np.uint8)
        rgba[..., 0] = rgba[..., 1] = rgba[..., 2] = 255
        rgba[..., 3] = a
        # cleared cells stay black-transparent (FONT0 shader reads RGB)
        rgba[a == 0] = 0
        out += sf.encode_bc7(rgba)
    assert len(out) == len(tpl), (len(out), len(tpl))
    (OUT / out_name).write_bytes(bytes(out))
    print(out_name, len(out))
    return bytes(out)

# ---- original quad pools (geometry entries) ----
orig = (ENG / 'console/1/sr1.prx').read_bytes()
def quads(base, n):
    return [struct.unpack_from('<7i', orig, base + 0x4000 + i * 28)
            for i in range(n)]
serif_quads = quads(0x1e1180, 440)
serif_page1 = [i for i, q in enumerate(serif_quads) if q[0] == 1]
menu_pool = list(range(135))
print('serif page1 quad pool', len(serif_page1))

# ---- serif atlas (FONT2) ----
serif_items = [dict(pua=p, label=l, text=t) for p, l, t in forms]
serif_alpha = pack(serif_items, 176)
assert len(serif_items) <= len(serif_page1)
for it, qi in zip(serif_items, serif_page1):
    it['quad'] = qi
write_dds('FONT2.DDS', serif_alpha, 'FONT2.DDS')
Image.fromarray(serif_alpha).save(OUT / 'FONT2_preview.png')

# ---- menu atlas (FONT0): Persian + ASCII + copyright ----
ascii_items = [dict(cp=c, label=chr(c), text=chr(c)) for c in range(32, 127)]
ascii_items.append(dict(cp=169, label='©', text='©'))
menu_items = [dict(pua=p, label=l, text=t) for p, l, t in forms]
menu_all = menu_items + ascii_items
menu_alpha = pack(menu_all, 160)
# geometry: ASCII first from existing pool, then Persian; overflow -> cave
pool = list(menu_pool)
for it in ascii_items:
    it['quad'] = pool.pop(0)
cave_quads = []
for it in menu_items:
    if pool:
        it['quad'] = pool.pop(0)
    else:
        it['quad'] = 1000 + len(cave_quads)   # cave marker, base added in C
        cave_quads.append(it)
print('menu cave quads', len(cave_quads), 'pool left', len(pool))
write_dds('FONT0.DDS', menu_alpha, 'FONT0.DDS')
Image.fromarray(menu_alpha).save(OUT / 'FONT0_preview.png')

# ---- emit C header + geometry patch list ----
form_idx = [255] * (len(LETTERS) * 4 + 1)
for i, (p, l, t) in enumerate(forms):
    form_idx[p] = i
def aq(items):
    return ','.join('{%d,%d}' % (it['adv'], it['quad']) for it in items)
def quad_entry(page, it):
    return (page, it['u'], it['v'], it['w'], it['h'], it['xoff'], it['yoff'])
hdr = []
hdr.append('// generated by build_atlas_v7.py - Vazirmatn-Regular clean atlas')
hdr.append(f'#define NFORMS {len(forms)}')
hdr.append('static const unsigned char FORM_IDX[%d]={%s};' % (
    len(form_idx), ','.join(str(v) for v in form_idx)))
hdr.append('static const short SERIF_AQ[NFORMS][2]={%s};' % aq(serif_items))
hdr.append('static const short MENU_AQ[NFORMS][2]={%s};' % aq(menu_items))
hdr.append('static const short MENU_ASCII_AQ[%d][2]={%s};' % (
    len(ascii_items), aq(ascii_items)))
hdr.append('static const int MENU_CAVE_QUADS[%d][7]={%s};' % (
    max(1, len(cave_quads)),
    ','.join('{%d,%d,%d,%d,%d,%d,%d}' % quad_entry(0, it)
             for it in cave_quads) or '{0,0,0,1,1,0,0}'))
(ENG / 'patch/atlas_tables.h').write_text('\n'.join(hdr) + '\n')

geo_patch = {  # geometry base VA -> {index: entry}
    'serif': {str(it['quad']): quad_entry(1, it) for it in serif_items},
    'menu': {str(it['quad']): quad_entry(0, it)
             for it in menu_all if it['quad'] < 1000},
}
(OUT / 'atlas_v7.json').write_text(json.dumps(
    {'forms': [(p, l) for p, l, t in forms],
     'serif': serif_items, 'menu': menu_items, 'ascii': ascii_items,
     'geo_patch': geo_patch}, ensure_ascii=False, indent=1))
print('atlas_tables.h + atlas_v7.json written')
for it in serif_items[:5] + menu_items[:3]:
    print(it)
