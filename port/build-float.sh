#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
EASYRPG_LLVM_SOURCE="${EASYRPG_LLVM_SOURCE:-/Users/petitstrawberry/Development/Rust/rust-scarlet/src/llvm-project}"
EASYRPG_CLANG_RESOURCE="$($SCARLET_PROBE_CC -print-resource-dir)"
mkdir -p evidence/native-float sysroot/lib
"$SCARLET_PROBE_CC" -target aarch64-none-elf -std=c++17 -ffreestanding \
  -fno-builtin -fno-stack-protector -fno-exceptions -fno-rtti -nostdinc \
  -isystem "$EASYRPG_CLANG_RESOURCE/include" \
  -isystem "$PWD/Scarlet/user/lib/scarlet-libc/include" \
  -I "$EASYRPG_LLVM_SOURCE/libc" -DLIBC_NAMESPACE=scarlet_float -DLIBC_FULL_BUILD \
  -O2 -MMD -MF evidence/native-float/dependencies.d \
  -c port/strtofloat.cpp -o evidence/native-float/strtofloat.o \
  > evidence/native-float/build.log 2>&1
llvm-ar crs sysroot/lib/libscarlet_float.a evidence/native-float/strtofloat.o
llvm-nm --undefined-only sysroot/lib/libscarlet_float.a > evidence/native-float/undefined.txt
