#!/bin/bash
# Build the native ScarletUI/SAS bridge reused by both runtime UI modes.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH OBJC_INCLUDE_PATH
: "${EASYRPG_EXISTING_PROJECT:?Set to the project containing the ScarletUI crate cache}"
EASYRPG_NATIVE_CACHE="$EASYRPG_EXISTING_PROJECT/.scarlet/cache/target/774b428ec77818cc/aarch64-unknown-scarlet/release/deps"
mkdir -p build-player-ui-bridge build-support/ui
EASYRPG_UI_RUST_FLAGS=(--edition=2024 --target aarch64-unknown-scarlet -C target-feature=+crt-static -C opt-level=2 -C panic=abort \
  --cfg 'feature="std"' -L "dependency=$EASYRPG_NATIVE_CACHE" \
  -L "dependency=$EASYRPG_NATIVE_CACHE/../../../release/deps" -L "dependency=$PWD/build-player-ui-bridge")
# Build the two pinned ScarletUI crates against the existing ABI-compatible
# native dependencies; the remaining UI/SGFX crates are reused.
rustc "${EASYRPG_UI_RUST_FLAGS[@]}" --crate-name scarlet_ui_renderer_sgfx --crate-type rlib \
  ScarletUI/crates/scarlet-ui-renderer-sgfx/src/lib.rs \
  --extern "scarlet_ui_core=$EASYRPG_NATIVE_CACHE/libscarlet_ui_core-f2ef6ecda7a3f9f0.rlib" \
  --extern "libm=$EASYRPG_NATIVE_CACHE/liblibm-c1d2762b045a026c.rlib" \
  --extern "sgfx=$EASYRPG_NATIVE_CACHE/libsgfx_core-02dd28754fc4886f.rlib" \
  -o build-player-ui-bridge/libscarlet_ui_renderer_sgfx.rlib >build-support/ui/renderer-build.log 2>&1
rustc "${EASYRPG_UI_RUST_FLAGS[@]}" --crate-name scarlet_ui_platform_sws --crate-type rlib \
  ScarletUI/crates/scarlet-ui-platform-sws/src/lib.rs \
  --extern "scarlet_ui_core=$EASYRPG_NATIVE_CACHE/libscarlet_ui_core-f2ef6ecda7a3f9f0.rlib" \
  --extern "scarlet_ui_renderer_sgfx=$PWD/build-player-ui-bridge/libscarlet_ui_renderer_sgfx.rlib" \
  --extern "sgfx=$EASYRPG_NATIVE_CACHE/libsgfx-ffa127204f2a7c6e.rlib" \
  --extern "sws_client=$EASYRPG_NATIVE_CACHE/libsws_client-1307fbcef21c29d1.rlib" \
  --extern "sws_protocol=$EASYRPG_NATIVE_CACHE/libsws_protocol-218cb9e9ae8a8410.rlib" \
  -o build-player-ui-bridge/libscarlet_ui_platform_sws.rlib >build-support/ui/platform-build.log 2>&1
# The cached SAS client uses a separate no_std core. Build its std adapter
# locally against the same native OS crate as ScarletUI instead of mixing cores.
rustc "${EASYRPG_UI_RUST_FLAGS[@]}" --crate-name sas_protocol --crate-type rlib \
  Scarlet/user/lib/sas-protocol/src/lib.rs -o build-player-ui-bridge/libsas_protocol.rlib \
  >build-support/ui/sas-protocol-build.log 2>&1
rustc "${EASYRPG_UI_RUST_FLAGS[@]}" --crate-name sas_client --crate-type rlib \
  Scarlet/user/lib/sas-client/src/lib.rs \
  --extern "sas_protocol=$PWD/build-player-ui-bridge/libsas_protocol.rlib" \
  --extern "scarlet_os=$EASYRPG_NATIVE_CACHE/libscarlet_os-c1691468587c28be.rlib" \
  -o build-player-ui-bridge/libsas_client.rlib >build-support/ui/sas-client-build.log 2>&1
# Immutable native crates compiled for the existing ScarletUI Vulkan demo.
rustc --edition=2024 --crate-name easyrpg_scarlet_ui --crate-type staticlib port/scarlet-ui/bridge.rs \
  --target aarch64-unknown-scarlet -C target-feature=+crt-static -C opt-level=2 -C panic=abort \
  -L "dependency=$EASYRPG_NATIVE_CACHE" -L "dependency=$EASYRPG_NATIVE_CACHE/../../../release/deps" \
  -L "dependency=$PWD/build-player-ui-bridge" \
  --extern "scarlet_ui_core=$EASYRPG_NATIVE_CACHE/libscarlet_ui_core-f2ef6ecda7a3f9f0.rlib" \
  --extern "scarlet_ui_platform_sws=$PWD/build-player-ui-bridge/libscarlet_ui_platform_sws.rlib" \
  --extern "scarlet_ui_renderer_sgfx=$PWD/build-player-ui-bridge/libscarlet_ui_renderer_sgfx.rlib" \
  --extern "sws_client=$EASYRPG_NATIVE_CACHE/libsws_client-1307fbcef21c29d1.rlib" \
  --extern "sas_client=$PWD/build-player-ui-bridge/libsas_client.rlib" \
  -o build-player-ui-bridge/libeasyrpg_scarlet_ui.a >build-support/ui/bridge-build.log 2>&1
