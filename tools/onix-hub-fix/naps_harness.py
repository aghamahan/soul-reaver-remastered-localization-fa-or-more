#!/usr/bin/env python3
"""Offline Unicorn harness: run Onix Hub 0x87d50 (generate) -> 0x8ef20 (parse blob)
-> 0x8f130 (span graph check) on synthetic plans. Read-only on the ELF."""
import struct, subprocess, sys
from unicorn import *
from unicorn.x86_const import *

ELF = 'onix-hub-v18.elf'
data = open(ELF, 'rb').read()

# GOT stubs from relocations
out = subprocess.check_output(['readelf', '-rW', ELF], text=True)
got = {}
for line in out.splitlines():
    p = line.split()
    if len(p) >= 5 and p[2] in ('R_X86_64_JUMP_SLOT', 'R_X86_64_GLOB_DAT'):
        got[int(p[0], 16)] = p[4].split('@')[0]

uc = Uc(UC_ARCH_X86, UC_MODE_64)
uc.ctl_set_cpu_model(UC_CPU_X86_HASWELL)
uc.reg_write(UC_X86_REG_CR0, (uc.reg_read(UC_X86_REG_CR0) | 0x2) & ~0x4)  # MP=1 EM=0
uc.reg_write(UC_X86_REG_CR4, uc.reg_read(UC_X86_REG_CR4) | (1 << 18) | (1 << 9) | (1 << 10))
uc.mem_map(0, 0x1000000)
uc.mem_write(0, data[0x4000:0x4000 + 0xc24000])  # LOAD segments: VA = fileoff - 0x4000
HEAP = 0x10000000; uc.mem_map(HEAP, 0x4000000)
STACK = 0x20000000; uc.mem_map(STACK, 0x100000)
STUB = 0x30000000; uc.mem_map(STUB, 0x10000)
heap_ptr = [HEAP]
def alloc(n):
    n = (n + 15) & ~15
    p = heap_ptr[0]; heap_ptr[0] += max(n, 16)
    uc.mem_write(p, b'\0' * max(n, 16))
    return p

stub_addr = {}
for i, (addr, name) in enumerate(sorted(got.items())):
    s = STUB + i * 0x10
    stub_addr[s] = name
    uc.mem_write(addr, struct.pack('<Q', s))

def rd(addr, n): return uc.mem_read(addr, n)
def cstr(addr):
    b = b''
    while True:
        c = bytes(rd(addr + len(b), 1))
        if c == b'\0': return b.decode('utf8', 'replace')
        b += c

def hook(uc, address, size, _):
    name = stub_addr.get(address)
    if not name: return
    rdi = uc.reg_read(UC_X86_REG_RDI); rsi = uc.reg_read(UC_X86_REG_RSI)
    rdx = uc.reg_read(UC_X86_REG_RDX); rcx = uc.reg_read(UC_X86_REG_RCX)
    r8 = uc.reg_read(UC_X86_REG_R8); r9 = uc.reg_read(UC_X86_REG_R9)
    rsp = uc.reg_read(UC_X86_REG_RSP)
    ret = struct.unpack('<Q', rd(rsp, 8))[0]
    res = 0
    if name in ('malloc',): res = alloc(rdi)
    elif name in ('calloc',): res = alloc(rdi * rsi)
    elif name in ('realloc',):
        res = alloc(rsi)
        if rdi: uc.mem_write(res, bytes(rd(rdi, rsi)))
    elif name in ('free',): res = 0
    elif name == 'memset':
        uc.mem_write(rdi, bytes([rsi & 0xff]) * rdx); res = rdi
    elif name in ('memcpy', 'memmove'):
        uc.mem_write(rdi, bytes(rd(rsi, rdx))); res = rdi
    elif name == 'memcmp':
        a, b = bytes(rd(rdi, rdx)), bytes(rd(rsi, rdx))
        res = (a > b) - (a < b)
    elif name in ('snprintf', 'vsnprintf', '__snprintf_chk'):
        fmt = cstr(rdx if name == 'snprintf' else rdx)
        args = [rcx, r8, r9]
        sp = rsp + 8
        for k in range(4):
            args.append(struct.unpack('<Q', rd(sp + k * 8, 8))[0])
        # crude %s %u %zu %d %llu substitution
        import re
        ai = [0]
        def sub(m):
            spec = m.group(0); v = args[ai[0]]; ai[0] += 1
            if spec.endswith('s'): return cstr(v)
            if 'x' in spec: return format(v, 'x')
            return str(v if v < 1 << 63 else v - (1 << 64))
        s = re.sub(r'%[-+ #0-9.*]*(?:ll|l|z|h)?[sudixXc]', sub, fmt)
        b = s.encode()[:max(rsi - 1, 0)] + b'\0'
        uc.mem_write(rdi, b); res = len(s)
    elif name == 'strlen': res = len(cstr(rdi))
    elif name == 'getenv': res = 0
    else:
        print('UNSTUBBED', name, hex(address)); res = 0
    uc.reg_write(UC_X86_REG_RAX, res & 0xffffffffffffffff)
    uc.reg_write(UC_X86_REG_RSP, rsp + 8)
    uc.reg_write(UC_X86_REG_RIP, ret)

uc.hook_add(UC_HOOK_CODE, hook)

def call(fn, args):
    rsp = STACK + 0xf0000
    uc.mem_write(rsp, struct.pack('<Q', 0xdead0000))
    regs = [UC_X86_REG_RDI, UC_X86_REG_RSI, UC_X86_REG_RDX, UC_X86_REG_RCX, UC_X86_REG_R8, UC_X86_REG_R9]
    for r, a in zip(regs, args): uc.reg_write(r, a)
    for i, a in enumerate(args[6:]):
        uc.mem_write(rsp + 8 + i * 8, struct.pack('<Q', a))
    uc.reg_write(UC_X86_REG_RSP, rsp)
    try:
        uc.emu_start(fn, 0xdead0000, count=20000000)
    except UcError as e:
        print('EMU ERR', e, 'rip', hex(uc.reg_read(UC_X86_REG_RIP)))
        raise
    return uc.reg_read(UC_X86_REG_RAX)

# enable AVX in guest: xsetbv(0, 7)
uc.mem_write(STUB + 0xf000, bytes.fromhex('b900000000b80700000031d20f01d0c3'))
call(STUB + 0xf000, [])

def make_plan(spans, boundaries, flags):
    """spans: list of (logical, comp, uncomp_len). boundaries: list of logical offsets."""
    plan = alloc(0x100)
    sp = alloc(0x30 * max(len(spans), 1))
    for i, (log, comp, ln) in enumerate(spans):
        base = sp + i * 0x30
        uc.mem_write(base, struct.pack('<QQQQiI', log, 0, comp, ln, 0, 0))
    ba = alloc(8 * max(len(boundaries), 1))
    for i, b in enumerate(boundaries):
        uc.mem_write(ba + i * 8, struct.pack('<Q', b))
    fa = 0
    if flags is not None:
        fa = alloc(max(len(flags), 1))
        uc.mem_write(fa, bytes(flags))
    term = boundaries[-1] if boundaries else 0
    uc.mem_write(plan, struct.pack('<QQQQQQ', sp, len(spans), term, term, ba, fa))
    uc.mem_write(plan + 0x30, struct.pack('<I', len(boundaries)))
    uc.mem_write(plan + 0xac, struct.pack('<III', 0, term // 0x40000 + 2, term // 0x40000 + 2))
    return plan

def run_case(name, spans, boundaries, flags):
    heap_ptr[0] = HEAP
    plan = make_plan(spans, boundaries, flags)
    outp = alloc(8)
    size = call(0x87d50, [plan, outp])
    blob = struct.unpack('<Q', rd(outp, 8))[0]
    print(f'[{name}] generate size={size} blob={hex(blob)}')
    if not blob or size == 0:
        print('  generator rejected'); return
    model = alloc(0x100)
    r = call(0x8ef20, [blob, size, model])
    errp = call(0x8e780, [])
    print(f'  parse blob r={r} err={cstr(errp)!r}')
    if r != 0: return
    out_spans = alloc(0x100); out_n = alloc(0x100)
    r = call(0x8f130, [model, out_spans, out_n])
    errp = call(0x8e780, [])
    print(f'  span graph r={r} err={cstr(errp)!r}')

B = 0x40000
run_case('clean 2 files', [(0, 0, B), (B, 0x10000, B)], [0, B, 2*B], [0, 0, 0x40])
run_case('tail span beyond terminal', [(0, 0, B), (B, 0x10000, B), (2*B, 0x20000, B)], [0, B, 2*B], [0, 0, 0x40])
run_case('continuation file with spans', [(0, 0, B), (B, 0x10000, B), (2*B, 0x20000, B)], [0, B, 2*B, 3*B], [0, 0x40, 0, 0x40])
run_case('zero-length file', [(0, 0, B), (B, 0x10000, B)], [0, B, B, 2*B], [0, 0, 0, 0x40])
