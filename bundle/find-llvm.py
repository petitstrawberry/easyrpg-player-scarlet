#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Locate the pinned LLVM source near a Scarlet project without changing it."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib

work = Path(sys.argv[1]).resolve()
project = Path(sys.argv[2]).resolve()
expected = json.loads((work / 'sources.lock.json').read_text())['external']['LLVM']['commit']
roots = [work, project, *project.parents]
for name in ('SCARLET_REPO_ROOT', 'EASYRPG_EXISTING_PROJECT'):
    if os.environ.get(name):
        roots.append(Path(os.environ[name]).resolve())
manifest = project / 'scarlet.toml'
if manifest.is_file():
    config = tomllib.loads(manifest.read_text())
    source = config.get('bsp', {}).get('kernel', {}).get('source')
    source = source.get('path') if isinstance(source, dict) else source
    if isinstance(source, str):
        roots.append((project / source).resolve().parent)

candidates = [work / 'deps/llvm-project']
for root in roots:
    candidates.extend((root / 'deps/llvm-project', root / 'src/llvm-project',
                       root.parent / 'llvm-project', root.parent / 'rust-scarlet/src/llvm-project',
                       root.parent / 'rust/src/llvm-project'))
for candidate in dict.fromkeys(candidates):
    if not all((candidate / part).is_dir() for part in ('libc', 'libcxx', 'runtimes')):
        continue
    revision = subprocess.run(['git', '-C', str(candidate), 'rev-parse', 'HEAD'],
                              capture_output=True, text=True)
    if revision.returncode == 0 and revision.stdout.strip() == expected:
        print(candidate.resolve())
        break
