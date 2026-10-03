#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
if [[ -n "${2:-}" ]]; then source "$2"; fi
cd "$1"
source env.sh
: "${EASYRPG_LLVM_SOURCE:?Set to the existing LLVM source used by the Scarlet runtime}"
: "${EASYRPG_EXISTING_PROJECT:?Set to the project containing the verified ScarletUI native cache}"
test -d "$EASYRPG_LLVM_SOURCE/runtimes"
test -d "$EASYRPG_EXISTING_PROJECT/.scarlet/cache/target/774b428ec77818cc/aarch64-unknown-scarlet/release/deps"
for EASYRPG_BUILD_TOOL in python3 git cargo rustc cmake ninja meson llvm-ar llvm-nm; do
  command -v "$EASYRPG_BUILD_TOOL" >/dev/null || { echo "Missing build tool: $EASYRPG_BUILD_TOOL" >&2; exit 1; }
done
python3 fetch-sources.py
cargo fetch --manifest-path Scarlet/user/lib/scarlet-libc/Cargo.toml --target aarch64-unknown-scarlet
cargo fetch --manifest-path Scarlet/user/lib/sws-client-c/Cargo.toml --target aarch64-unknown-scarlet
bash port/build-player.sh
