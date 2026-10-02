#!/bin/bash
# All source, build, install and caches stay in this isolated workspace.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH OBJC_INCLUDE_PATH
for EASYRPG_SOURCE in deps/zlib deps/libpng deps/pixman-0.44.2 deps/fmt deps/libm liblcf inih SDL2; do
  test -d "$EASYRPG_SOURCE" || { echo "Missing pinned source: $EASYRPG_SOURCE" >&2; exit 1; }
done
bash port/build-libcxx.sh
bash port/build-sdl2.sh
EASYRPG_CMAKE=(-G Ninja -DCMAKE_TOOLCHAIN_FILE="$PWD/port/scarlet-aarch64.cmake" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PWD/sysroot")
cmake --fresh -S port/inih -B build-inih "${EASYRPG_CMAKE[@]}" >evidence/inih-configure-current.log 2>&1
cmake --build build-inih --parallel 2 >evidence/inih-build-current.log 2>&1
cmake --install build-inih >evidence/inih-install-current.log 2>&1
cmake --fresh -S deps/zlib -B build-zlib "${EASYRPG_CMAKE[@]}" >evidence/zlib-configure.log 2>&1
cmake --build build-zlib --target zlibstatic --parallel 2 >evidence/zlib-build.log 2>&1
cp build-zlib/libzlibstatic.a sysroot/lib/libz.a
cp deps/zlib/zlib.h build-zlib/zconf.h sysroot/include/
cmake --fresh -S deps/libpng -B build-png "${EASYRPG_CMAKE[@]}" \
  -DPNG_SHARED=OFF -DPNG_STATIC=ON -DPNG_TESTS=OFF -DPNG_TOOLS=OFF -DPNG_ARM_NEON=off >evidence/png-configure.log 2>&1
cmake --build build-png --parallel 2 >evidence/png-build.log 2>&1
cmake --install build-png >evidence/png-install.log 2>&1
cmake --fresh -S deps/fmt -B build-fmt "${EASYRPG_CMAKE[@]}" -DSCARLET_USE_LIBCXX=ON \
  -DBUILD_SHARED_LIBS=OFF -DFMT_OS=OFF -DFMT_DOC=OFF -DFMT_TEST=OFF >evidence/fmt-configure.log 2>&1
cmake --build build-fmt --parallel 2 >evidence/fmt-build.log 2>&1
cmake --install build-fmt >evidence/fmt-install.log 2>&1
bash port/build-pixman.sh
bash port/build-iconv.sh
cmake --fresh -S liblcf -B build-liblcf "${EASYRPG_CMAKE[@]}" -DSCARLET_USE_LIBCXX=ON \
  -DBUILD_SHARED_LIBS=OFF -DLIBLCF_WITH_ICU=OFF -DLIBLCF_WITH_XML=OFF \
  -DLIBLCF_ENABLE_TOOLS=OFF -DLIBLCF_ENABLE_TESTS=OFF -DLIBLCF_UPDATE_MIMEDB=OFF >evidence/liblcf-configure-current.log 2>&1
cmake --build build-liblcf --parallel 2 >evidence/liblcf-build-current.log 2>&1
cmake --install build-liblcf >evidence/liblcf-install-current.log 2>&1
cmake --fresh -S Player -B build-player "${EASYRPG_CMAKE[@]}" -DSCARLET_USE_LIBCXX=ON \
  -DBUILD_SHARED_LIBS=OFF -DPLAYER_TARGET_PLATFORM=SDL2 -DPLAYER_AUDIO_BACKEND=OFF \
  -DPLAYER_WITH_FREETYPE=OFF -DPLAYER_WITH_HARFBUZZ=OFF -DPLAYER_WITH_LHASA=OFF \
  -DPLAYER_WITH_NLOHMANN_JSON=OFF -DPLAYER_ENABLE_TESTS=OFF -DPLAYER_ENABLE_BENCHMARKS=OFF \
  >evidence/player-configure-current.log 2>&1
cmake --build build-player --parallel 2 >evidence/player-build-current.log 2>&1
python3 port/mark-player.py
