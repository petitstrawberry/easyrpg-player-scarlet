#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source env.sh
if [[ "${1:-}" != --existing-runtime ]]; then bash port/build-libcxx.sh; fi
python3 port/build-probe.py --cxx
EASYRPG_EXISTING_PROJECT="${EASYRPG_EXISTING_PROJECT:-/Users/petitstrawberry/Development/Rust/Scarlet/projects/aarch64-limine-full}"
EASYRPG_CXX_GUEST="$(mktemp -d "$PWD/evidence/guest-cxx.XXXXXX")"
cp -a Scarlet/bundles/base/fs/. "$EASYRPG_CXX_GUEST/"
mkdir -p "$EASYRPG_CXX_GUEST/bin"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/init" "$EASYRPG_CXX_GUEST/init"
cp "$EASYRPG_EXISTING_PROJECT/.scarlet/staging/initramfs/bin/scarlet-ld" "$EASYRPG_CXX_GUEST/bin/"
cp evidence/native-cxx/native-cxx-probe "$EASYRPG_CXX_GUEST/bin/"
rustc port/guest-cxx-init.rs --target aarch64-unknown-scarlet \
  -C target-feature=+crt-static -C link-arg=--no-dynamic-linker \
  -C opt-level=2 -C panic=abort -o "$EASYRPG_CXX_GUEST/bin/cxx-test-init"
python3 Scarlet/tools/loader-smoke/run-qemu.py --accel hvf \
  --kernel evidence/guest-sws-kernel --staging "$EASYRPG_CXX_GUEST" \
  --cmdline 'console=ttyS0 init=/init init.console=/dev/tty0 init.exec=/bin/cxx-test-init' \
  --output "${EASYRPG_CXX_OUTPUT:-$PWD/evidence/qemu-cxx-corrected}" --timeout 60 --limine-cache "$EASYRPG_EXISTING_PROJECT/.scarlet/images/.cache"
