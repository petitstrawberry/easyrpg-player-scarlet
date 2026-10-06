#!/bin/bash
# Shell-local setup only. See docs/BUILD.md for the verified environment.
set -euo pipefail
EASYRPG_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$EASYRPG_ROOT/env.local.sh" ]]; then source "$EASYRPG_ROOT/env.local.sh"; fi
: "${SCARLET_RUST_TOOLCHAIN:?Set to the existing Scarlet Rust toolchain root}"
: "${SCARLET_PROBE_CC:?Set to the existing standalone LLVM clang executable}"
export PATH="$SCARLET_RUST_TOOLCHAIN/bin:$PATH"
export SCARLET_RUST_TOOLCHAIN SCARLET_PROBE_CC
export CARGO_HOME="$EASYRPG_ROOT/cargo-home"
export CARGO_TARGET_DIR="$EASYRPG_ROOT/target"
export CARGO_ENCODED_RUSTFLAGS=$'--cfg\x1fgetrandom_backend="custom"\x1f-C\x1ftarget-feature=+crt-static\x1f-C\x1frelocation-model=pic'
mkdir -p "$CARGO_HOME" "$CARGO_TARGET_DIR" "$EASYRPG_ROOT/build-support"
