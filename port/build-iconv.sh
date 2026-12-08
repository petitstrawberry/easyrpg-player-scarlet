#!/bin/bash
# GNU libiconv, native static library only; no host installation or CLI tools.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH OBJC_INCLUDE_PATH
mkdir -p build-iconv
cd build-iconv
EASYRPG_RESOURCE="$($SCARLET_PROBE_CC -print-resource-dir)"
CC="$SCARLET_PROBE_CC --target=aarch64-none-elf" AR="$(command -v llvm-ar)" \
RANLIB="$(command -v llvm-ranlib)" NM="$(command -v llvm-nm)" LD="$(command -v ld.lld)" \
CFLAGS="-O2 -fPIC -ffreestanding -fno-stack-protector -nostdinc -isystem $PWD/../ScarletSDK/scarlet-libc/include -isystem $EASYRPG_RESOURCE/include" \
LDFLAGS="-nostdlib -static -fuse-ld=lld -Wl,-e,_start" \
LIBS="$SCARLET_RUST_TOOLCHAIN/lib/rustlib/aarch64-unknown-scarlet/lib/scarlet-crt0.o -Wl,--start-group $PWD/../sysroot/lib/libscarlet_compat.a $PWD/../sysroot/lib/libscarlet_float.a $PWD/../sysroot/lib/libscarlet_c.a -Wl,--end-group" \
../deps/libiconv-1.18/configure --build="$(sh ../deps/libiconv-1.18/build-aux/config.guess)" --host=aarch64-none-elf \
  --prefix="$PWD/../sysroot" --disable-shared --enable-static --disable-nls \
  >../build-support/iconv-configure.log 2>&1
make lib/localcharset.h >../build-support/iconv-header.log 2>&1
# Recompile if this directory was previously configured with host binutils.
make -C lib clean >../build-support/iconv-clean.log 2>&1
make -C lib -j2 >../build-support/iconv-build.log 2>&1
cp lib/.libs/libiconv.a ../sysroot/lib/
cp include/iconv.h ../sysroot/include/
