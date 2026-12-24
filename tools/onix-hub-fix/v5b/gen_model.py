#!/usr/bin/env python3
"""Synthetic near-real NAPS plan model.

Plan span layout (generate 0x87d50 input, stride 0x30):
  +0x00 logical u64, +0x08 len u64, +0x10 comp u64, +0x18 complen u64,
  +0x20 uncomplen i32, +0x24 type u32, +0x28 force_run u32, +0x2c entry u32
force_run semantics from 0x878e0: 1 if previous base entry was RUN
(and comp discontinuous or entry%16!=0); overlay final loop sets
force = comp_discontinuity or previous span absent for re-encoded spans.
Here force pattern = base RUN positions from a first serializer pass
(alignment RUN every ~15 spans + discontinuity RUNs), which is the
density a real base blob produces. Lengths irregular/unaligned.
"""
import random, struct, sys, json

def base_run_spans(gaps):
    """Serializer entry generation (orig) -> set of span idx preceded by RUN."""
    n = len(gaps) + 1  # + terminal
    g = list(gaps) + [1]
    entries = 0; run_spans = set()
    for i in range(n):
        insert = False
        if g[i] != 0:
            insert = True
        elif entries % 16 == 0:
            insert = True
        else:
            r14 = entries; rbx = i + 1; j = i
            while True:
                if g[j] >= 1: r14 += 1
                if r14 % 16 == 0:
                    insert = True; break
                if rbx >= n: break
                r14 += 1; rbx += 1; j += 1
                if r14 % 16 == 0: break
        if insert:
            run_spans.add(i); entries += 1
        entries += 1
    return run_spans, entries

def build(n_spans, seed, gap_start=None):
    rng = random.Random(seed)
    gap_len = 55; appended = 504; meta = 95; reenc = 77
    if gap_start is None:
        gap_start = int(n_spans * 0.4)
    gap_end = gap_start + gap_len
    app_start = n_spans - appended - meta
    meta_start = n_spans - meta
    assert gap_end < app_start
    # irregular unaligned lengths <= 0x20000 (Cblock cap in serializer)
    # avg len ~0x21618 so variant B total logical ~= 42761*256KiB (log)
    lens = [rng.randrange(0x19001, 0x29c31) | 1 for _ in range(n_spans)]
    complens = [max(0x801, int(l * rng.uniform(0.35, 0.95)) | 1) for l in lens]
    # comp discontinuities: re-encoded spans + appended start + meta start
    disc = set(rng.sample(range(1, app_start), reenc)) | {app_start, meta_start}
    logical = []; comp = []
    lo = 0; co = 0x10000
    for i in range(n_spans):
        if i in disc:
            co += rng.randrange(0x1000, 0x40000) | 1
        logical.append(lo); comp.append(co)
        lo += lens[i]; co += complens[i]
    total_logical = lo; total_comp = co
    gaps = [1 if i in disc else 0 for i in range(n_spans)]
    run_spans, base_entries = base_run_spans(gaps)
    force = [1 if i in run_spans else 0 for i in range(n_spans)]
    # appended/meta spans are new: force only on discontinuity (overlay rule)
    for i in range(app_start, n_spans):
        force[i] = 1 if i in disc else 0
    # bounds: file segments of random span counts; gap segment = 55 spans;
    # appended segment, metadata segment at end. Flag 0x40 on gap start
    # bound and terminal bound (harness convention).
    bounds = [0]; flags = [0]; seg_starts = [0]
    i = 0
    while i < n_spans:
        if i == gap_start:
            nxt = gap_end
        elif i < gap_start:
            nxt = min(gap_start, i + rng.choice([1,1,2,2,3]))
        elif i < app_start:
            nxt = min(app_start, i + rng.choice([1,1,2,2,3]))
        elif i == app_start:
            nxt = meta_start
        else:
            nxt = n_spans
        if nxt >= n_spans:
            bounds.append(total_logical); flags.append(0x40)
            i = n_spans
        else:
            bounds.append(logical[nxt])
            flags.append(0x40 if nxt == gap_start else 0)
            seg_starts.append(nxt)
            i = nxt
    present = [0 if gap_start <= i < gap_end else 1 for i in range(n_spans)]
    meta_info = dict(n_spans=n_spans, seed=seed, gap_start=gap_start,
        gap_len=gap_len, appended=appended, meta_tail=meta, reencoded=reenc,
        discontinuities=len(disc), force_run=sum(force),
        base_entries=base_entries, nbounds=len(bounds),
        total_logical=total_logical, total_comp=total_comp,
        logical_256k_spans=(total_logical + 0x3ffff) // 0x40000,
        present_spans=sum(present))
    return meta_info, lens, complens, logical, comp, force, present, bounds, flags

def write(path, n_spans, seed, gap_start=None):
    info, lens, complens, logical, comp, force, present, bounds, flags = \
        build(n_spans, seed, gap_start)
    with open(path, 'wb') as f:
        f.write(struct.pack('<QQQQ', info['n_spans'], len(bounds),
                            info['total_logical'], info['total_comp']))
        for i in range(n_spans):
            f.write(struct.pack('<QQQQiIII', logical[i], lens[i], comp[i],
                                complens[i], lens[i], 0, force[i], present[i]))
        for b, fl in zip(bounds, flags):
            f.write(struct.pack('<QB7x', b, fl))
    json.dump(info, open(path + '.json', 'w'), indent=1)
    print(path, json.dumps(info))

if __name__ == '__main__':
    # variant A: task scale 42761 plan spans; variant B: exact log scale.
    write('model_a_42761.bin', 42761, seed=20261225)
    # 81988 plan spans: graph denominator in log; present 81933, gap 55
    write('model_b_81988.bin', 81988, seed=20261225)
