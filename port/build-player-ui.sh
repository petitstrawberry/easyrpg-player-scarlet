#!/bin/bash
# Compatibility entrypoint: the native Player now includes both UIs.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
bash port/build-player-unified.sh "$@"
