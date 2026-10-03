#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
if [[ -n "${2:-}" ]]; then source "$2"; fi
EASYRPG_BUNDLE_PROJECT="${3:-$PWD}"
export EASYRPG_EXISTING_PROJECT="${EASYRPG_EXISTING_PROJECT:-$EASYRPG_BUNDLE_PROJECT}"
EASYRPG_BUNDLE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$1"
source env.sh
for EASYRPG_BUILD_TOOL in python3 git cargo rustc cmake ninja meson llvm-ar llvm-nm; do
  command -v "$EASYRPG_BUILD_TOOL" >/dev/null || { echo "Missing build tool: $EASYRPG_BUILD_TOOL" >&2; exit 1; }
done
if [[ -z "${EASYRPG_LLVM_SOURCE:-}" ]]; then
  EASYRPG_LLVM_SOURCE="$(python3 "$EASYRPG_BUNDLE_DIR/find-llvm.py" "$PWD" "$EASYRPG_BUNDLE_PROJECT")"
fi
export EASYRPG_LLVM_SOURCE
EASYRPG_CACHE_KEY="$(python3 "$EASYRPG_BUNDLE_DIR/build-cache.py" key "${2:-}")"
if [[ "${EASYRPG_BUNDLE_REBUILD:-0}" != 1 ]] && \
    python3 "$EASYRPG_BUNDLE_DIR/build-cache.py" hit "$EASYRPG_CACHE_KEY"; then
  echo 'easyrpg-player bundle: using cached Player (build inputs and binary unchanged)' >&2
  exit 0
fi
# Never leave a success stamp behind after a failed or interrupted rebuild.
rm -f dist/build-cache.json
if [[ -z "${EASYRPG_LLVM_SOURCE:-}" ]]; then
  echo 'Fetching the pinned LLVM source for the Player build.' >&2
  python3 fetch-sources.py --with-llvm
  EASYRPG_LLVM_SOURCE="$PWD/deps/llvm-project"
else
  python3 fetch-sources.py
fi
export EASYRPG_LLVM_SOURCE
test -d "$EASYRPG_LLVM_SOURCE/runtimes" || { echo "LLVM source has no runtimes directory: $EASYRPG_LLVM_SOURCE" >&2; exit 1; }
test -d "$EASYRPG_EXISTING_PROJECT/.scarlet/cache/target/774b428ec77818cc/aarch64-unknown-scarlet/release/deps" || {
  echo "ScarletUI crate cache not found in $EASYRPG_EXISTING_PROJECT; set EASYRPG_EXISTING_PROJECT to a project that contains it." >&2
  exit 1
}
cargo fetch --manifest-path Scarlet/user/lib/scarlet-libc/Cargo.toml --target aarch64-unknown-scarlet
cargo fetch --manifest-path Scarlet/user/lib/sws-client-c/Cargo.toml --target aarch64-unknown-scarlet
EASYRPG_CACHE_KEY="$(python3 "$EASYRPG_BUNDLE_DIR/build-cache.py" key "${2:-}")"
bash port/build-player.sh
if [[ "$EASYRPG_CACHE_KEY" == "$(python3 "$EASYRPG_BUNDLE_DIR/build-cache.py" key "${2:-}")" ]]; then
  python3 "$EASYRPG_BUNDLE_DIR/build-cache.py" record "$EASYRPG_CACHE_KEY"
else
  echo 'easyrpg-player bundle: build inputs changed during compilation; cache not recorded' >&2
fi
