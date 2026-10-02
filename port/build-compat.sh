#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
EASYRPG_LLVM_SOURCE="${EASYRPG_LLVM_SOURCE:-/Users/petitstrawberry/Development/Rust/rust-scarlet/src/llvm-project}"
EASYRPG_CLANG_RESOURCE="$($SCARLET_PROBE_CC -print-resource-dir)"
mkdir -p evidence/native-compat sysroot/lib
EASYRPG_COMPAT_FLAGS=(-target aarch64-none-elf -ffreestanding -fno-builtin -fno-stack-protector -nostdinc -isystem "$PWD/Scarlet/user/lib/scarlet-libc/include" -isystem "$EASYRPG_CLANG_RESOURCE/include" -O2)
"$SCARLET_PROBE_CC" "${EASYRPG_COMPAT_FLAGS[@]}" -std=c11 -Wall -Wextra -Werror -c port/native-locale.c -o evidence/native-compat/locale.o >evidence/native-compat/locale-build.log 2>&1
"$SCARLET_PROBE_CC" "${EASYRPG_COMPAT_FLAGS[@]}" -std=c++17 -fno-exceptions -fno-rtti \
  -I "$EASYRPG_LLVM_SOURCE/libc" -DLIBC_NAMESPACE=scarlet_format -DLIBC_FULL_BUILD \
  -DLIBC_ERRNO_MODE=6 -DLIBC_COPT_USE_C_ASSERT -DLIBC_COPT_PRINTF_DISABLE_STRERROR \
  -DNDEBUG -MMD -MF evidence/native-compat/dependencies.d \
  -c port/native-format.cpp -o evidence/native-compat/format.o >evidence/native-compat/format-build.log 2>&1
llvm-ar crs sysroot/lib/libscarlet_compat.a evidence/native-compat/{locale,format}.o
for EASYRPG_JUMP in setjmp longjmp; do
  "$SCARLET_PROBE_CC" "${EASYRPG_COMPAT_FLAGS[@]}" -std=c++17 -fno-exceptions -fno-rtti \
    -I "$EASYRPG_LLVM_SOURCE/libc" -DLIBC_NAMESPACE=scarlet_jump -DLIBC_FULL_BUILD \
    -DLIBC_COPT_PUBLIC_PACKAGING \
    -c "$EASYRPG_LLVM_SOURCE/libc/src/setjmp/aarch64/$EASYRPG_JUMP.cpp" \
    -o "evidence/native-compat/$EASYRPG_JUMP.o" >"evidence/native-compat/$EASYRPG_JUMP-build.log" 2>&1
done
llvm-ar crs sysroot/lib/libscarlet_compat.a evidence/native-compat/{setjmp,longjmp}.o
for EASYRPG_ABI in native-cxxabi native-main; do
  "$SCARLET_PROBE_CC" "${EASYRPG_COMPAT_FLAGS[@]}" -std=c11 -Wall -Wextra -Werror \
    -c "port/$EASYRPG_ABI.c" -o "evidence/native-compat/$EASYRPG_ABI.o" \
    >"evidence/native-compat/$EASYRPG_ABI-build.log" 2>&1
done
llvm-ar crs sysroot/lib/libscarlet_compat.a evidence/native-compat/native-cxxabi.o
cp evidence/native-compat/native-main.o sysroot/lib/scarlet-main.o
llvm-nm --undefined-only sysroot/lib/libscarlet_compat.a >evidence/native-compat/undefined.txt
