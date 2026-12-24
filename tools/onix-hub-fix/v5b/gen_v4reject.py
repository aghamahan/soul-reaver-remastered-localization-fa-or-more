#!/usr/bin/env python3
"""Build model_c_v4reject.bin from sim_dump arrays (seed 26, gap_start 20000,
disc pairs). Same construction as gen_model but disc/force from C sweep."""
import random, struct, json
n = 81988
data = open('arrays_v4reject.bin', 'rb').read()
disc, force, in_gap = data[:n], data[n:2*n], data[2*n:3*n]
rng = random.Random(99)
lens = [rng.randrange(0x19001, 0x29c31) | 1 for _ in range(n)]
complens = [max(0x801, int(l * rng.uniform(0.35, 0.95)) | 1) for l in lens]
logical = []; comp = []; lo = 0; co = 0x10000
for i in range(n):
    if disc[i]:
        co += rng.randrange(0x1000, 0x40000) | 1
    logical.append(lo); comp.append(co)
    lo += lens[i]; co += complens[i]
gap_start = in_gap.index(1); gap_end = gap_start + 55
app_start = n - 504 - 95; meta_start = n - 95
bounds = [0]; flags = [0]; i = 0
while i < n:
    if i == gap_start: nxt = gap_end
    elif i < gap_start: nxt = min(gap_start, i + rng.choice([1, 1, 2, 2, 3]))
    elif i < app_start: nxt = min(app_start, i + rng.choice([1, 1, 2, 2, 3]))
    elif i == app_start: nxt = meta_start
    else: nxt = n
    if nxt >= n:
        bounds.append(lo); flags.append(0x40); i = n
    else:
        bounds.append(logical[nxt])
        flags.append(0x40 if nxt == gap_start else 0); i = nxt
present = [0 if in_gap[i] else 1 for i in range(n)]
info = dict(n_spans=n, variant='C v4-reject (sim sweep seed26 gs20000 disc-pairs)',
            gap_start=gap_start, gap_len=55, appended=504, meta_tail=95,
            reencoded=77, discontinuities=sum(disc), force_run=sum(force),
            nbounds=len(bounds), total_logical=lo, total_comp=co,
            logical_256k_spans=(lo + 0x3ffff) // 0x40000,
            present_spans=sum(present))
with open('model_c_v4reject.bin', 'wb') as f:
    f.write(struct.pack('<QQQQ', n, len(bounds), lo, co))
    for i in range(n):
        f.write(struct.pack('<QQQQiIII', logical[i], lens[i], comp[i],
                            complens[i], lens[i], 0, force[i], present[i]))
    for b, fl in zip(bounds, flags):
        f.write(struct.pack('<QB7x', b, fl))
json.dump(info, open('model_c_v4reject.bin.json', 'w'), indent=1)
print(json.dumps(info))
