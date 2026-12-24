// v6 hook entries for sr1.prx.
//
// Fixes vs entry2.S (v4/v5):
//  1. NULL string guard: original width dereferences rdi at 0x1a8b86
//     (cmp byte [r14],0) with no NULL check -- proven crash site of v5
//     (RIP offset 0x1a8b86, caller draw 0x1a920e). If rdi==0 we return
//     immediately (eax=0, xmm0=0) instead of calling the original.
//  2. Stack buffer lifetime: the 4096-byte transform buffer stays
//     allocated while the original function runs. We CALL the
//     trampoline (prologue + jmp orig+6) and only tear the frame down
//     after it returns. v5 deallocated first, then jmp'd, so the
//     original frame overlapped the buffer tail.
//  3. Lookup entry stack alignment: 5 pushes + sub 16 keeps
//     rsp%16==0 before call (v5: 4 pushes => misaligned by 8).
//  4. Lookup page arg (r8d) is zeroed only when the input code was
//     PUA (translated); non-PUA codes keep their original page.
//     v5 zeroed r8d unconditionally.
//  5. xmm0..3 and rsi/rdx/rcx/r8/r9 preserved across the C call;
//     movups (no alignment assumption).
//
// Frame (draw/width): entry rsp%16==8, [rsp]=return address.
//   push rbp; push rsi,rdx,rcx,r8,r9   (48 bytes, rsp%16==8)
//   sub $4248                          (rsp%16==0 before any call)
//   buffer  = [rsp, rsp+4096)
//   xmm save= [rsp+4096, rsp+4160)
//   saved r9=[rsp+4248] r8=[rsp+4256] rcx=[rsp+4264]
//         rdx=[rsp+4272] rsi=[rsp+4280] rbp=[rsp+4288] ret=[rsp+4296]
//
// Variant defines (patch_sr1_v6.py):
//   FA_DO_DRAW / FA_DO_WIDTH: 1 = use transformed string,
//                             0 = passthrough (C still called, result
//                                 ignored; diag ladder)
//   FA_DO_LOOKUP:             1 = translate PUA, 0 = passthrough
#ifndef FA_DO_DRAW
#define FA_DO_DRAW 1
#endif
#ifndef FA_DO_WIDTH
#define FA_DO_WIDTH 1
#endif
#ifndef FA_DO_LOOKUP
#define FA_DO_LOOKUP 1
#endif

    .section .text.entry,"ax"

    .macro DRAWLIKE name, tramp, do_transform
    .globl \name
\name:
    test %rdi, %rdi
    je .Lnull_\name
    push %rbp
    push %rsi; push %rdx; push %rcx; push %r8; push %r9
    sub $4248, %rsp
    movups %xmm0, 4096(%rsp)
    movups %xmm1, 4112(%rsp)
    movups %xmm2, 4128(%rsp)
    movups %xmm3, 4144(%rsp)
    mov %rdi, 4160(%rsp)
    mov %rsp, %rsi
    mov $4096, %edx
    call fa_transform
.if \do_transform
    mov %rax, %rdi
.else
    mov 4160(%rsp), %rdi
.endif
    movups 4096(%rsp), %xmm0
    movups 4112(%rsp), %xmm1
    movups 4128(%rsp), %xmm2
    movups 4144(%rsp), %xmm3
    mov 4248(%rsp), %r9
    mov 4256(%rsp), %r8
    mov 4264(%rsp), %rcx
    mov 4272(%rsp), %rdx
    mov 4280(%rsp), %rsi
    call \tramp
    add $4288, %rsp
    pop %rbp
    ret
.Lnull_\name:
    xor %eax, %eax
    xorps %xmm0, %xmm0
    ret
    .endm

    DRAWLIKE blob_start, tramp_draw, FA_DO_DRAW
    DRAWLIKE width_entry, tramp_width, FA_DO_WIDTH

    .globl lookup_entry
lookup_entry:          // glyph lookup hook entry (0x1aa560)
    // edi=cp, rsi=layers, rdx=count, ecx=font_class, r8d=page
    push %rsi; push %rdx; push %rcx; push %r8; push %r9
    sub $16, %rsp
    // flag at 0(%rsp): 1 if input cp in PUA range 0xE000..0xF8FF
    movl $0, 0(%rsp)
    cmp $0xE000, %edi
    jb .Llk_call
    cmp $0xF8FF, %edi
    ja .Llk_call
    movl $1, 0(%rsp)
.Llk_call:
    mov %edi, 4(%rsp)
    mov %ecx, %esi
    call hook_lookup_cp
.if FA_DO_LOOKUP
    mov %eax, %edi
.else
    mov 4(%rsp), %edi
.endif
    mov 0(%rsp), %eax
    add $16, %rsp
    pop %r9; pop %r8; pop %rcx; pop %rdx; pop %rsi
.if FA_DO_LOOKUP
    test %eax, %eax
    je .Llk_keep_page
    xor %r8d, %r8d
.Llk_keep_page:
.endif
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
    .section .note.GNU-stack,"",@progbits
