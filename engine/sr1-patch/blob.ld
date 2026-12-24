SECTIONS {
  . = 0;
  .text : { *(.text.entry) *(.text*) }
  .rodata : { *(.rodata*) }
  .bss : { *(.bss*) *(COMMON) }
  /DISCARD/ : { *(.note*) *(.eh_frame*) *(.comment) }
}
