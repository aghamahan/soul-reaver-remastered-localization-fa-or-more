    .section .text.entry,"ax"
    .globl blob_start
blob_start:            # draw hook entry (0x1a9140)
    push %rsi; push %rdx; push %rcx; push %r8; push %r9
    sub $4208, %rsp
    movups %xmm0, 4096(%rsp)
    movups %xmm1, 4112(%rsp)
    movups %xmm2, 4128(%rsp)
    movups %xmm3, 4144(%rsp)
    mov %rsp, %rsi
    mov $4096, %edx
    call fa_transform
    mov %rax, %rdi
    movups 4096(%rsp), %xmm0
    movups 4112(%rsp), %xmm1
    movups 4128(%rsp), %xmm2
    movups 4144(%rsp), %xmm3
    add $4208, %rsp
    pop %r9; pop %r8; pop %rcx; pop %rdx; pop %rsi
    jmp tramp_draw
    .globl width_entry
width_entry:           # width hook entry (0x1a8b30)
    push %rsi; push %rdx; push %rcx; push %r8; push %r9
    sub $4208, %rsp
    movups %xmm0, 4096(%rsp)
    movups %xmm1, 4112(%rsp)
    movups %xmm2, 4128(%rsp)
    movups %xmm3, 4144(%rsp)
    mov %rsp, %rsi
    mov $4096, %edx
    call fa_transform
    mov %rax, %rdi
    movups 4096(%rsp), %xmm0
    movups 4112(%rsp), %xmm1
    movups 4128(%rsp), %xmm2
    movups 4144(%rsp), %xmm3
    add $4208, %rsp
    pop %r9; pop %r8; pop %rcx; pop %rdx; pop %rsi
    jmp tramp_width
    .globl lookup_entry
lookup_entry:          # glyph lookup hook entry (0x1aa560)
    push %rsi; push %rdx; push %rcx; push %r8
    mov %ecx, %esi
    call hook_lookup_cp
    pop %r8; pop %rcx; pop %rdx; pop %rsi
    mov %eax, %edi
    xor %r8d, %r8d
    jmp tramp_lookup
    .globl tramp_draw
tramp_draw:
    push %rbp; mov %rsp, %rbp; push %r15
    jmp orig_draw6
    .globl tramp_width
tramp_width:
    push %rbp; mov %rsp, %rbp; push %r15
    jmp orig_width6
    .globl tramp_lookup
tramp_lookup:
    push %rbp; mov %rsp, %rbp; push %r15
    jmp orig_lookup6
