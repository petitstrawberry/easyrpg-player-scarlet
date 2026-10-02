#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH OBJC_INCLUDE_PATH
mkdir -p evidence/native-audio
cmake -S port/speexdsp -B build-speexdsp -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/port/scarlet-aarch64.cmake" -DCMAKE_INSTALL_PREFIX="$PWD/sysroot" \
  >evidence/native-audio/speex-configure.log 2>&1
cmake --build build-speexdsp --parallel 2 >evidence/native-audio/speex-build.log 2>&1
cmake --install build-speexdsp >evidence/native-audio/speex-install.log 2>&1
cmake -S deps/mpg123-1.33.7/ports/cmake -B build-mpg123 -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/port/scarlet-aarch64.cmake" -DCMAKE_INSTALL_PREFIX="$PWD/sysroot" \
  -DBUILD_SHARED_LIBS=OFF -DBUILD_LIBOUT123=OFF -DBUILD_PROGRAMS=OFF -DBUILD_TESTING=OFF \
  -DARCH_IS_ARM64=OFF -DARCH_IS_ARM32=OFF -DHAVE_ARCH_IS_ARM64=OFF -DHAVE_ARCH_IS_ARM32=OFF \
  >evidence/native-audio/mpg123-configure.log 2>&1
cmake --build build-mpg123 --target libmpg123 --parallel 2 >evidence/native-audio/mpg123-build.log 2>&1
# Install the decoder target and generated API, never host tools.
cp build-mpg123/src/libmpg123/libmpg123.a sysroot/lib/
cp deps/mpg123-1.33.7/src/include/{mpg123,fmt123}.h sysroot/include/
mkdir -p sysroot/lib/cmake/mpg123
cat >sysroot/lib/cmake/mpg123/mpg123Config.cmake <<EOF
add_library(MPG123::libmpg123 STATIC IMPORTED)
set_target_properties(MPG123::libmpg123 PROPERTIES IMPORTED_LOCATION "$PWD/sysroot/lib/libmpg123.a" INTERFACE_INCLUDE_DIRECTORIES "$PWD/sysroot/include")
EOF
