#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
: "${EASYRPG_LLVM_SOURCE:?Set to the LLVM source used by the Scarlet runtime}"
EASYRPG_CLANG_RESOURCE="$($SCARLET_PROBE_CC -print-resource-dir)"
mkdir -p build-support/float sysroot/lib
"$SCARLET_PROBE_CC" -target aarch64-none-elf -std=c++17 -ffreestanding \
  -fPIC -fno-builtin -fno-stack-protector -fno-exceptions -fno-rtti -nostdinc \
  -isystem "$EASYRPG_CLANG_RESOURCE/include" \
  -isystem "$PWD/Scarlet/user/lib/scarlet-libc/include" \
  -I "$EASYRPG_LLVM_SOURCE/libc" -DLIBC_NAMESPACE=scarlet_float -DLIBC_FULL_BUILD \
  -O2 -MMD -MF build-support/float/dependencies.d \
  -c port/strtofloat.cpp -o build-support/float/strtofloat.o \
  > build-support/float/build.log 2>&1
llvm-ar crs sysroot/lib/libscarlet_float.a build-support/float/strtofloat.o
llvm-nm --undefined-only sysroot/lib/libscarlet_float.a > build-support/float/undefined.txt
