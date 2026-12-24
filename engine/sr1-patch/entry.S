    .section .text.entry,"ax"
    .globl blob_start
blob_start:
    jmp hook_next
    .globl lookup_entry
lookup_entry:
    # edi=cp rsi=layers rdx=count ecx=class r8d=page
    push %rsi; push %rdx; push %rcx; push %r8
    mov %ecx,%esi
    call hook_lookup_cp
    pop %r8; pop %rcx; pop %rdx; pop %rsi
    mov %eax,%edi
    xor %r8d,%r8d
    jmp tramp_lookup
    .globl tramp_next
tramp_next:
    push %rbp; mov %rsp,%rbp; push %r15
    jmp orig_next6
    .globl tramp_lookup
tramp_lookup:
    push %rbp; mov %rsp,%rbp; push %r15
    jmp orig_lookup6
