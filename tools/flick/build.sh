#!/bin/bash
# Builds flick.bin and flick.sym (committed, so publishing does not need a compiler). Needs clang, lld, llvm.
cd "$(dirname "$0")" || exit 1
clang --target=armv6k-none-eabihf -mcpu=mpcore -mfpu=vfp2 -mfloat-abi=hard -marm -Os -ffreestanding -fno-builtin \
      -fno-pic -fno-jump-tables -fno-zero-initialized-in-bss -mno-unaligned-access -Wall -Wno-unused -c flick.c -o /tmp/flick.o &&
ld.lld -T sdk.ld /tmp/flick.o -o /tmp/flick.elf || exit 1
OC=$(command -v llvm-objcopy || ls /usr/bin/llvm-objcopy-* | tail -1)
NM=$(command -v llvm-nm || ls /usr/bin/llvm-nm-* | tail -1)
"$OC" -O binary -j .all /tmp/flick.elf flick.bin
"$NM" /tmp/flick.elf | awk '$3 ~ /^(hook_|help_|flick_faces)/ {print $1, $3}' > flick.sym
ls -l flick.bin; cat flick.sym
