#!/bin/bash
# Build the native ScarletUI/SAS bridge reused by both runtime UI modes.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH OBJC_INCLUDE_PATH
mkdir -p build-player-ui-bridge build-support/ui
# Cargo builds a single native std dependency graph with the selected compiler.
# No prebuilt SDK crates or compiler-specific RLib filenames are required.
CARGO_ENCODED_RUSTFLAGS=$'--cfg\x1fgetrandom_backend="custom"\x1f-C\x1ftarget-feature=+crt-static\x1f-C\x1frelocation-model=pic' \
  cargo build --locked --manifest-path port/scarlet-ui/Cargo.toml \
    --target aarch64-unknown-scarlet --release \
    >build-support/ui/bridge-build.log 2>&1
cp "$CARGO_TARGET_DIR/aarch64-unknown-scarlet/release/libeasyrpg_scarlet_ui.a" \
  build-player-ui-bridge/libeasyrpg_scarlet_ui.a
