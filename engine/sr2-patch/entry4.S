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
\name:
    test %rdi, %rdi
    je .Lnull_\name
    push %rbp
    push %rsi; push %rdx; push %rcx; push %r8; push %r9
    sub $1176, %rsp
    movups %xmm0, 1024(%rsp)
    movups %xmm1, 1040(%rsp)
    movups %xmm2, 1056(%rsp)
    movups %xmm3, 1072(%rsp)
    mov %rdi, 1088(%rsp)
    mov %r10, 1096(%rsp)
    mov %rsp, %rsi
    mov $1024, %edx
    call fa_transform
.if FA_MODE == 0
    mov 1088(%rsp), %rdi        // diag-noop: original string
.else
    mov %rax, %rdi              // transformed (or original if no Persian)
.endif
    movups 1024(%rsp), %xmm0    // scale / x restored
    movups 1040(%rsp), %xmm1
    movups 1056(%rsp), %xmm2
    movups 1072(%rsp), %xmm3
    mov 1176(%rsp), %r9
    mov 1184(%rsp), %r8
    mov 1192(%rsp), %rcx
    mov 1200(%rsp), %rdx
    mov 1208(%rsp), %rsi        // align flag restored exactly
    mov 1096(%rsp), %r10
    call *%r10                  // original; buffer alive in our frame
    add $1216, %rsp             // epilogue: frame only, xmm0/eax untouched
    pop %rbp
    ret
.Lnull_\name:
    xor %eax, %eax
    xorps %xmm0, %xmm0
    ret
    .endm

    .globl blob_start
blob_start:
    lea tramp_draw(%rip), %r10
    jmp common_entry
    .globl width_entry
width_entry:
    lea tramp_width(%rip), %r10
    ENTRY common_entry, tramp_draw, 1

    .globl lookup_entry
lookup_entry:          // SR2: button private cp + ASCII page0 first
    cmp $0xE200, %edi
    jb .Llk_ascii
    lea -0xE200(%rdi), %eax
    cmp $32, %eax
    ja .Llk_ascii
    cmp $15, %eax
    jbe .Lbtn32
    cmp $18, %eax
    jbe .Lbtn66
    cmp $25, %eax
    jbe .Lbtn205
    lea 206(%rax), %edi
    jmp .Lbtn_done
.Lbtn32:
    lea 32(%rax), %edi
    jmp .Lbtn_done
.Lbtn66:
    mov $66, %edi
    sub %eax, %edi
    jmp .Lbtn_done
.Lbtn205:
    lea 205(%rax), %edi
.Lbtn_done:
    push $1
    pop %r8
    jmp tramp_lookup
.Llk_ascii:
    cmp $32, %edi
    jb .Llk_body
    cmp $126, %edi
    jbe .Llk_page0
    cmp $169, %edi
    jne .Llk_body
.Llk_page0:
    xor %r8d, %r8d
.Llk_body:
    // edi=cp, rsi=count_ptr (may be NULL in measure), rdx=layers,
    // ecx=font_class, r8d=page. Verified from original callers:
    // draw 0x1a92ec lea rsi,[rbp-0x54] count, lea rdx,[rbp-0x50] layers;
    // measure 0x1a8c0a lea rdx,[rbp-0x50] layers, xor esi,esi.
    push %rsi; push %rdx; push %rcx; push %r8; push %r9
    sub $16, %rsp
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
    mov 4(%rsp), %edi
    add $16, %rsp
    pop %r9; pop %r8; pop %rcx; pop %rdx; pop %rsi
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
    push %rsi; push %rdx
    sub $272, %rsp              // rsp%16==0 at call below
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
.globl reader_entry
reader_entry:          // token reader match tail SR2 0x581258
    cmp $1280, %ebx
    jbe .Lreader_ok
    mov $1280, %ebx
.Lreader_ok:
    xor %ecx, %ecx
    mov %ebx, %eax
.Ldivloop:
    cmp $40, %eax
    jb .Ldivdone
    sub $40, %eax
    inc %ecx
    jmp .Ldivloop
.Ldivdone:
    add $0xE200, %ecx
    mov -0x48(%rbp), %r12
    mov -0x50(%rbp), %r14
    mov -0x30(%rbp), %rbx
    mov $1, %eax
    mov %ecx, (%r14)
    jmp 0x581276
    .section .note.GNU-stack,"",@progbits

