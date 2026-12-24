// v7 hook entries for sr1.prx.
//
// Align-fix vs entry3.S (v6, whole text shifted right on console):
// measure and draw get separate explicit entries. Every input register
// (rdi, esi align flag, edx, ecx, r8, r9, xmm0..3) is saved before the
// C transform call and restored exactly before calling the original;
// the original is CALLed (stack buffer stays alive); the epilogue only
// tears the frame down and NEVER restores xmm0/eax, so the measure
// width in xmm0 reaches the caller untouched. NULL guard kept (v5
// crash site: original width dereferences NULL at 0x1a8b86).
//
// FA_MODE: 0 = diag-noop (transform+lookup passthrough, new epilogue)
//          1 = align-fix (transform + borrowed-code lookup, v6 atlas)
//          2 = atlasTTF  (transform + clean-atlas lookup_full)
#ifndef FA_MODE
#define FA_MODE 1
#endif

    .section .text.entry,"ax"

    // Shared frame: entry rsp%16==8, [rsp]=return address.
    // push rbp,rsi,rdx,rcx,r8,r9 (48B) + sub 4248 => rsp%16==0 at calls.
    // buffer=[rsp,rsp+4096) xmm save=[rsp+4096,+4160) saved rdi=[rsp+4160]
    // saved r9=[rsp+4248] r8=[rsp+4256] rcx=[rsp+4264] rdx=[rsp+4272]
    //       rsi=[rsp+4280] rbp=[rsp+4288] ret=[rsp+4296]
    .macro ENTRY name, tramp, isdraw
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
.if \isdraw
    // v11 settings/menu: Persian draw, flag 0, scale>=0.45 -> center
    // (x=0) and scale x1.25. Subtitle layout path untouched.
    // v15: settings caller is the only Persian flag-0 draw with
    // ecx=0x200 (0x19c138 title, 0x19c2f7 items). Only it gets flag
    // 0x42: bit 0x40 + host menu mode selects class 15 menu/OG path
    // (immediate at 0x1a9249 restored to 15 in v15). Press/tutorial
    // (ecx=0) get flag 2 again: v14 HD branch moved them out of frame
    // and settings slicing was unchanged, so HD was not the cause.
    cmp 4160(%rsp), %rax
    je .Lnocenter_\name
    cmpq $0, 4280(%rsp)
    jne .Lnocenter_\name
    cmpl $0x3ee66666, 4128(%rsp)
    jb .Lnocenter_\name
    movq $2, 4280(%rsp)
    cmpq $0x200, 4264(%rsp)
    jne .Lcenter_\name
    movq $0x42, 4280(%rsp)
.Lcenter_\name:
    movl $0, 4096(%rsp)
    mov $0x3fa00000, %ecx       // 1.25f; NOT eax: rax = transformed ptr
    movd %ecx, %xmm1
    movss 4128(%rsp), %xmm0
    mulss %xmm1, %xmm0
    movss %xmm0, 4128(%rsp)
.Lnocenter_\name:
.endif
.if FA_MODE == 0
    mov 4160(%rsp), %rdi        // diag-noop: original string
.else
    mov %rax, %rdi              // transformed (or original if no Persian)
.endif
    movups 4096(%rsp), %xmm0    // scale / x restored
    movups 4112(%rsp), %xmm1
    movups 4128(%rsp), %xmm2
    movups 4144(%rsp), %xmm3
    mov 4248(%rsp), %r9
    mov 4256(%rsp), %r8
    mov 4264(%rsp), %rcx
    mov 4272(%rsp), %rdx
    mov 4280(%rsp), %rsi        // align flag restored exactly
    call \tramp                 // original; buffer alive in our frame
    add $4288, %rsp             // epilogue: frame only, xmm0/eax untouched
    pop %rbp
    ret
.Lnull_\name:
    xor %eax, %eax
    xorps %xmm0, %xmm0
    ret
    .endm

    ENTRY blob_start, tramp_draw, 1      // draw    0x1a9140
    ENTRY width_entry, tramp_width, 0    // measure 0x1a8b30

    .globl lookup_entry
lookup_entry:          // glyph lookup hook entry (0x1aa560)
    // edi=cp, rsi=count_ptr (may be NULL in measure), rdx=layers,
    // ecx=font_class, r8d=page. Verified from original callers:
    // draw 0x1a92ec lea rsi,[rbp-0x54] count, lea rdx,[rbp-0x50] layers;
    // measure 0x1a8c0a lea rdx,[rbp-0x50] layers, xor esi,esi.
    push %rsi; push %rdx; push %rcx; push %r8; push %r9
    sub $16, %rsp
    movl $0, 0(%rsp)              // flag: input cp was PUA
    cmp $0xE000, %edi
    jb .Llk_mode
    cmp $0xF8FF, %edi
    ja .Llk_mode
    movl $1, 0(%rsp)
.Llk_mode:
.if FA_MODE == 2
    // hook_lookup_full(cp, font_class, layers, count) -> advance or -1
    mov %edi, 4(%rsp)
    mov %ecx, %esi
    mov 40(%rsp), %rdx            # saved rdx = layers (arg3)
    mov 48(%rsp), %rcx            # saved rsi = count_ptr (arg4, may be NULL)
    call hook_lookup_full
    test %eax, %eax
    js .Llk_orig                  // -1: original path, args restored below
    add $16, %rsp
    pop %r9; pop %r8; pop %rcx; pop %rdx; pop %rsi
    ret                           // eax = advance, layer filled by C
.Llk_orig:
    // Translate PUA punctuation/unknown via hook_lookup_cp first
    // (non-PUA returns cp unchanged), then original lookup, page 0
    // for translated PUA so the ASCII cell is found.
    mov 4(%rsp), %edi
    mov 32(%rsp), %esi            # saved rcx = font_class
    call hook_lookup_cp
    mov %eax, %edi
    mov 0(%rsp), %eax             # PUA flag
    add $16, %rsp
    pop %r9; pop %r8; pop %rcx; pop %rdx; pop %rsi
    test %eax, %eax
    je .Llk_keep_page2
    xor %r8d, %r8d
.Llk_keep_page2:
    jmp tramp_lookup
.else
    mov %edi, 4(%rsp)
    mov %ecx, %esi
    call hook_lookup_cp
.if FA_MODE == 0
    mov 4(%rsp), %edi             // diag-noop: passthrough
.else
    mov %eax, %edi                // translated borrowed code
.endif
    mov 0(%rsp), %eax
    add $16, %rsp
    pop %r9; pop %r8; pop %rcx; pop %rdx; pop %rsi
.if FA_MODE == 1
    test %eax, %eax
    je .Llk_keep_page
    xor %r8d, %r8d                // PUA translated: page 0
.Llk_keep_page:
.endif
    jmp tramp_lookup
.endif

.if FA_MODE == 2
    // Layout/wrap hook entry (0x1a9aa0): rdi=str, esi=flag, edx=color,
    // xmm0=x, xmm1=y, xmm2=scale, xmm3=maxw. fa_layout handles centered
    // Persian exactly and returns line count >=0; -1 = fall through to
    // the original layout with every argument restored exactly.
    .globl layout_entry
layout_entry:
    test %rdi, %rdi
    je tramp_layout             // original handles NULL itself
    push %rbp
    push %rsi; push %rdx; push %rcx; push %r8; push %r9
    sub $248, %rsp              // rsp%16==0 at call below
    movups %xmm0, 0(%rsp)
    movups %xmm1, 16(%rsp)
    movups %xmm2, 32(%rsp)
    movups %xmm3, 48(%rsp)
    mov %rdi, 64(%rsp)
    call fa_layout              // args already in rdi/esi/edx/xmm0..3
    test %eax, %eax
    js .Llayout_orig
    add $288, %rsp              // frame + saved regs, keep eax
    pop %rbp
    ret
.Llayout_orig:
    mov 64(%rsp), %rdi
    movups 0(%rsp), %xmm0
    movups 16(%rsp), %xmm1
    movups 32(%rsp), %xmm2
    movups 48(%rsp), %xmm3
    mov 280(%rsp), %rsi         // flag
    mov 272(%rsp), %rdx         // color
    add $288, %rsp
    pop %rbp
    jmp tramp_layout
    .globl tramp_layout
tramp_layout:
    push %rbp; mov %rsp, %rbp; push %r15
    jmp orig_layout6
.endif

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
