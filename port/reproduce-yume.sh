#!/bin/bash
# Compatibility entrypoint for the SDL2 mode of the unified native Player.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export EASYRPG_TEST_UI="${EASYRPG_TEST_UI:-sdl2}"
bash port/reproduce-yume-ui.sh "$@"
