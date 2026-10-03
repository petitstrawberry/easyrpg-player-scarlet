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
    if before['osabi'] not in (0, 3) or before['elf_type'] != 'EXEC':
        raise SystemExit('Player must be an AArch64 static executable before packaging')
    if any(before[key] for key in ('interpreter', 'needed', 'tls', 'undefined_relocated_symbols')):
        raise SystemExit('Player contains unsupported runtime dependencies')
    marked = bytearray(raw)
    marked[7] = 83
    binary.write_bytes(marked)
    audit(scarlet=True)
    binary.chmod(0o755)
    binary.replace(dist / 'easyrpg-player')

print(f'Built {dist / "easyrpg-player"}')
