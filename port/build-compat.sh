#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
: "${EASYRPG_LLVM_SOURCE:?Set to the LLVM source used by the Scarlet runtime}"
EASYRPG_CLANG_RESOURCE="$($SCARLET_PROBE_CC -print-resource-dir)"
mkdir -p build-support/compat sysroot/lib
EASYRPG_COMPAT_FLAGS=(-target aarch64-none-elf -fPIC -ffreestanding -fno-builtin -fno-stack-protector -nostdinc -isystem "$PWD/ScarletSDK/scarlet-libc/include" -isystem "$EASYRPG_CLANG_RESOURCE/include" -O2)
"$SCARLET_PROBE_CC" "${EASYRPG_COMPAT_FLAGS[@]}" -std=c11 -Wall -Wextra -Werror -c port/native-locale.c -o build-support/compat/locale.o >build-support/compat/locale-build.log 2>&1
"$SCARLET_PROBE_CC" "${EASYRPG_COMPAT_FLAGS[@]}" -std=c++17 -fno-exceptions -fno-rtti \
  -I "$EASYRPG_LLVM_SOURCE/libc" -DLIBC_NAMESPACE=scarlet_format -DLIBC_FULL_BUILD \
  -DLIBC_ERRNO_MODE=6 -DLIBC_COPT_USE_C_ASSERT -DLIBC_COPT_PRINTF_DISABLE_STRERROR \
  -DNDEBUG -MMD -MF build-support/compat/dependencies.d \
  -c port/native-format.cpp -o build-support/compat/format.o >build-support/compat/format-build.log 2>&1
# Integer float rounding is supplied by the pinned native SDK companion.
"$SCARLET_PROBE_CC" "${EASYRPG_COMPAT_FLAGS[@]}" -std=c11 -Wall -Wextra -Werror \
  -c ScarletSDK/scarlet-libc/native/lrint.c -o build-support/compat/lrint.o \
  >build-support/compat/lrint-build.log 2>&1
llvm-ar crs sysroot/lib/libscarlet_compat.a build-support/compat/{locale,format,lrint}.o
for EASYRPG_JUMP in setjmp longjmp; do
  "$SCARLET_PROBE_CC" "${EASYRPG_COMPAT_FLAGS[@]}" -std=c++17 -fno-exceptions -fno-rtti \
    -I "$EASYRPG_LLVM_SOURCE/libc" -DLIBC_NAMESPACE=scarlet_jump -DLIBC_FULL_BUILD \
    -DLIBC_COPT_PUBLIC_PACKAGING \
    -c "$EASYRPG_LLVM_SOURCE/libc/src/setjmp/aarch64/$EASYRPG_JUMP.cpp" \
    -o "build-support/compat/$EASYRPG_JUMP.o" >"build-support/compat/$EASYRPG_JUMP-build.log" 2>&1
done
llvm-ar crs sysroot/lib/libscarlet_compat.a build-support/compat/{setjmp,longjmp}.o
for EASYRPG_ABI in native-cxxabi native-main; do
  "$SCARLET_PROBE_CC" "${EASYRPG_COMPAT_FLAGS[@]}" -std=c11 -Wall -Wextra -Werror \
    -c "port/$EASYRPG_ABI.c" -o "build-support/compat/$EASYRPG_ABI.o" \
    >"build-support/compat/$EASYRPG_ABI-build.log" 2>&1
done
llvm-ar crs sysroot/lib/libscarlet_compat.a build-support/compat/native-cxxabi.o
cp build-support/compat/native-main.o sysroot/lib/scarlet-main.o
llvm-nm --undefined-only sysroot/lib/libscarlet_compat.a >build-support/compat/undefined.txt
