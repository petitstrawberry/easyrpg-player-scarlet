#!/bin/bash
# Build the separate ScarletUI experiment without changing the SDL Player.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH OBJC_INCLUDE_PATH
EASYRPG_EXISTING_PROJECT="${EASYRPG_EXISTING_PROJECT:-/Users/petitstrawberry/Development/Rust/Scarlet/projects/aarch64-limine-full}"
EASYRPG_NATIVE_CACHE="$EASYRPG_EXISTING_PROJECT/.scarlet/cache/target/774b428ec77818cc/aarch64-unknown-scarlet/release/deps"
mkdir -p build-player-ui-bridge evidence/native-player-ui
EASYRPG_UI_RUST_FLAGS=(--edition=2024 --target aarch64-unknown-scarlet -C target-feature=+crt-static -C opt-level=2 -C panic=abort \
  --cfg 'feature="std"' -L "dependency=$EASYRPG_NATIVE_CACHE" \
  -L "dependency=$EASYRPG_NATIVE_CACHE/../../../release/deps" -L "dependency=$PWD/build-player-ui-bridge")
# Two isolated ScarletUI crates add a scaled framebuffer extension. All other
# UI/SGFX crates are reused; original source checkouts and caches stay untouched.
rustc "${EASYRPG_UI_RUST_FLAGS[@]}" --crate-name scarlet_ui_renderer_sgfx --crate-type rlib \
  deps/scarlet-ui-display/renderer/src/lib.rs \
  --extern "scarlet_ui_core=$EASYRPG_NATIVE_CACHE/libscarlet_ui_core-f2ef6ecda7a3f9f0.rlib" \
  --extern "libm=$EASYRPG_NATIVE_CACHE/liblibm-c1d2762b045a026c.rlib" \
  --extern "sgfx=$EASYRPG_NATIVE_CACHE/libsgfx_core-02dd28754fc4886f.rlib" \
  -o build-player-ui-bridge/libscarlet_ui_renderer_sgfx.rlib >evidence/native-player-ui/renderer-build.log 2>&1
rustc "${EASYRPG_UI_RUST_FLAGS[@]}" --crate-name scarlet_ui_platform_sws --crate-type rlib \
  deps/scarlet-ui-display/platform/src/lib.rs \
  --extern "scarlet_ui_core=$EASYRPG_NATIVE_CACHE/libscarlet_ui_core-f2ef6ecda7a3f9f0.rlib" \
  --extern "scarlet_ui_renderer_sgfx=$PWD/build-player-ui-bridge/libscarlet_ui_renderer_sgfx.rlib" \
  --extern "sgfx=$EASYRPG_NATIVE_CACHE/libsgfx-ffa127204f2a7c6e.rlib" \
  --extern "sws_client=$EASYRPG_NATIVE_CACHE/libsws_client-1307fbcef21c29d1.rlib" \
  --extern "sws_protocol=$EASYRPG_NATIVE_CACHE/libsws_protocol-218cb9e9ae8a8410.rlib" \
  -o build-player-ui-bridge/libscarlet_ui_platform_sws.rlib >evidence/native-player-ui/platform-build.log 2>&1
# Immutable native crates compiled for the existing ScarletUI Vulkan demo.
rustc --edition=2024 --crate-name easyrpg_scarlet_ui --crate-type staticlib port/scarlet-ui/bridge.rs \
  --target aarch64-unknown-scarlet -C target-feature=+crt-static -C opt-level=2 -C panic=abort \
  -L "dependency=$EASYRPG_NATIVE_CACHE" -L "dependency=$EASYRPG_NATIVE_CACHE/../../../release/deps" \
  -L "dependency=$PWD/build-player-ui-bridge" \
  --extern "scarlet_ui_core=$EASYRPG_NATIVE_CACHE/libscarlet_ui_core-f2ef6ecda7a3f9f0.rlib" \
  --extern "scarlet_ui_platform_sws=$PWD/build-player-ui-bridge/libscarlet_ui_platform_sws.rlib" \
  --extern "scarlet_ui_renderer_sgfx=$PWD/build-player-ui-bridge/libscarlet_ui_renderer_sgfx.rlib" \
  --extern "sws_client=$EASYRPG_NATIVE_CACHE/libsws_client-1307fbcef21c29d1.rlib" \
  -o build-player-ui-bridge/libeasyrpg_scarlet_ui.a >evidence/native-player-ui/bridge-build.log 2>&1
cmake -S Player-scarlet-ui -B build-player-ui -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/port/scarlet-aarch64.cmake" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX="$PWD/sysroot" -DSCARLET_USE_LIBCXX=ON -DBUILD_SHARED_LIBS=OFF \
  -DPLAYER_TARGET_PLATFORM=ScarletUI -DSCARLET_UI_BRIDGE="$PWD/build-player-ui-bridge/libeasyrpg_scarlet_ui.a" \
  -DPLAYER_AUDIO_BACKEND=OFF -DPLAYER_WITH_FREETYPE=OFF -DPLAYER_WITH_HARFBUZZ=OFF \
  -DPLAYER_WITH_LHASA=OFF -DPLAYER_WITH_NLOHMANN_JSON=OFF -DPLAYER_ENABLE_TESTS=OFF \
  -DPLAYER_ENABLE_BENCHMARKS=OFF >evidence/native-player-ui/configure.log 2>&1
cmake --build build-player-ui --parallel 2 >evidence/native-player-ui/player-build.log 2>&1
python3 port/mark-player-ui.py
