#!/bin/bash
# All source, build, install and caches stay in this isolated workspace.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH OBJC_INCLUDE_PATH
for EASYRPG_SOURCE in deps/zlib deps/libpng deps/pixman-0.44.2 deps/fmt liblcf inih SDL2; do
  test -d "$EASYRPG_SOURCE" || { echo "Missing pinned source: $EASYRPG_SOURCE" >&2; exit 1; }
done
bash port/build-libcxx.sh
bash port/build-sdl2.sh
EASYRPG_CMAKE=(-G Ninja -DCMAKE_TOOLCHAIN_FILE="$PWD/port/scarlet-aarch64.cmake" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PWD/sysroot")
cmake --fresh -S port/inih -B build-inih "${EASYRPG_CMAKE[@]}" >build-support/inih-configure-current.log 2>&1
cmake --build build-inih --parallel 2 >build-support/inih-build-current.log 2>&1
cmake --install build-inih >build-support/inih-install-current.log 2>&1
cmake --fresh -S deps/zlib -B build-zlib "${EASYRPG_CMAKE[@]}" >build-support/zlib-configure.log 2>&1
cmake --build build-zlib --target zlibstatic --parallel 2 >build-support/zlib-build.log 2>&1
cp build-zlib/libzlibstatic.a sysroot/lib/libz.a
cp deps/zlib/zlib.h build-zlib/zconf.h sysroot/include/
cmake --fresh -S deps/libpng -B build-png "${EASYRPG_CMAKE[@]}" \
  -DPNG_SHARED=OFF -DPNG_STATIC=ON -DPNG_TESTS=OFF -DPNG_TOOLS=OFF -DPNG_ARM_NEON=off >build-support/png-configure.log 2>&1
cmake --build build-png --parallel 2 >build-support/png-build.log 2>&1
cmake --install build-png >build-support/png-install.log 2>&1
cmake --fresh -S deps/fmt -B build-fmt "${EASYRPG_CMAKE[@]}" -DSCARLET_USE_LIBCXX=ON \
  -DBUILD_SHARED_LIBS=OFF -DFMT_OS=OFF -DFMT_DOC=OFF -DFMT_TEST=OFF >build-support/fmt-configure.log 2>&1
cmake --build build-fmt --parallel 2 >build-support/fmt-build.log 2>&1
cmake --install build-fmt >build-support/fmt-install.log 2>&1
bash port/build-pixman.sh
bash port/build-iconv.sh
cmake --fresh -S liblcf -B build-liblcf "${EASYRPG_CMAKE[@]}" -DSCARLET_USE_LIBCXX=ON \
  -DBUILD_SHARED_LIBS=OFF -DLIBLCF_WITH_ICU=OFF -DLIBLCF_WITH_XML=OFF \
  -DLIBLCF_ENABLE_TOOLS=OFF -DLIBLCF_ENABLE_TESTS=OFF -DLIBLCF_UPDATE_MIMEDB=OFF >build-support/liblcf-configure-current.log 2>&1
cmake --build build-liblcf --parallel 2 >build-support/liblcf-build-current.log 2>&1
cmake --install build-liblcf >build-support/liblcf-install-current.log 2>&1
bash port/build-audio-deps.sh
bash port/build-player-unified.sh
