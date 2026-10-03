#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
EASYRPG_BUNDLE_SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$EASYRPG_BUNDLE_SCRIPT_DIR/build-player.py" "$@"
