#!/bin/bash
# Build/install only into this workspace. Native AArch64; no host libc/SDL.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
bash port/build-float.sh
bash port/build-compat.sh
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH OBJC_INCLUDE_PATH
mkdir -p evidence/sdl-native sysroot/lib sysroot/include
cargo build --manifest-path Scarlet/user/lib/scarlet-libc/Cargo.toml \
  --target aarch64-unknown-scarlet --features external-format --release --offline > evidence/sdl-native/libc-build.log 2>&1
cargo build --manifest-path Scarlet/user/lib/sws-client-c/Cargo.toml \
  --target aarch64-unknown-scarlet --release --offline > evidence/sdl-native/sws-build.log 2>&1
cp target/aarch64-unknown-scarlet/release/libscarlet_c.a sysroot/lib/
cp target/aarch64-unknown-scarlet/release/libsws_client_c.a sysroot/lib/
cp Scarlet/user/lib/sws-client-c/include/sws_client.h sysroot/include/
cmake --fresh -S SDL2 -B build-sdl2-native -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/port/scarlet-aarch64.cmake" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PWD/sysroot" \
  -DSDL_SCARLET_VIDEO=ON -DSDL_SHARED=OFF -DSDL_STATIC=ON \
  -DSDL_TEST=OFF -DSDL_TESTS=OFF -DSDL_LIBC=ON -DSDL_AUDIO=OFF \
  -DSDL_THREADS=ON -DSDL_TIMERS=ON -DSDL_JOYSTICK=OFF -DSDL_HAPTIC=OFF \
  -DSDL_SENSOR=OFF -DSDL_POWER=OFF -DSDL_LOADSO=OFF -DSDL_OPENGL=OFF \
  -DSDL_OPENGLES=OFF -DSDL_VULKAN=OFF -DSDL_RENDER=ON \
  -DSDL_DUMMYVIDEO=ON -DSDL_OFFSCREEN=OFF > evidence/sdl-native/configure.log 2>&1
cmake --build build-sdl2-native --parallel 2 > evidence/sdl-native/build.log 2>&1
cmake --install build-sdl2-native > evidence/sdl-native/install.log 2>&1
echo "Native SDL2 installed under $PWD/sysroot (static, SWS software video)."
