#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check the linked Player, assign Scarlet OSABI and publish dist/easyrpg-player."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent.parent
dist = root / 'dist'
dist.mkdir(exist_ok=True)
raw = (root / 'build-player-unified/easyrpg-player').read_bytes()

with tempfile.TemporaryDirectory(prefix='.player-', dir=dist) as temporary:
    binary = Path(temporary) / 'easyrpg-player'
    binary.write_bytes(raw)

    def audit(scarlet=False):
        args = [sys.executable, str(root / 'Scarlet/tools/elf_audit.py'), '--machine', 'aarch64']
        if scarlet:
            args.append('--scarlet')
        return json.loads(subprocess.check_output([*args, str(binary)], text=True))[0]

    before = audit()
    if before['osabi'] not in (0, 3) or before['elf_type'] != 'DYN':
        raise SystemExit('Player must be an AArch64 PIE before packaging')
    if before['interpreter'] != '/bin/scarlet-ld':
        raise SystemExit('Player must use the native /bin/scarlet-ld interpreter')
    # scarlet-ld supplies the SDK C runtime's optional inherited environment.
    # Keep this exception weak-only; arbitrary or required data imports remain errors.
    unsupported = {
        symbol['name'] for symbol in before['undefined_relocated_symbols']
        if symbol['name'] not in {'dlopen', 'dlsym', 'dlclose', 'dlerror'}
        and not (symbol['name'] == 'environ' and symbol['binding'] == 'WEAK')
    }
    if unsupported:
        raise SystemExit(f'Player contains unsupported imports: {sorted(unsupported)}')
    if any(before[key] for key in ('needed', 'tls', 'textrel', 'relr', 'symbol_versioning')):
        raise SystemExit('Player contains unsupported runtime dependencies')
    marked = bytearray(raw)
    marked[7] = 83
    binary.write_bytes(marked)
    audit(scarlet=True)
    binary.chmod(0o755)
    binary.replace(dist / 'easyrpg-player')

print(f'Built {dist / "easyrpg-player"}')
