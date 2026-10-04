#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""cargo-scarlet script adapter; build in the caller's cache, then stage ELF."""
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile


def validate_player(binary):
    data = binary.read_bytes()
    if len(data) < 64 or data[:8] != b'\x7fELF\x02\x01\x01\x53':
        raise ValueError('expected a 64-bit little-endian Scarlet ELF (OSABI 83)')
    header = struct.unpack_from('<16sHHIQQQIHHHHHH', data)
    if header[1] not in (2, 3) or header[2:4] != (183, 1) or header[8] != 64:
        raise ValueError('expected an AArch64 executable ELF')
    entry, offset, size, count = header[4], header[5], header[9], header[10]
    if size != 56 or not count or offset < 64 or offset + size * count > len(data):
        raise ValueError('invalid ELF program header table')
    entry_ok = False
    interpreter = None
    dynamic = False
    for i in range(count):
        kind, flags, start, address, _, file_size, memory_size, _ = struct.unpack_from(
            '<IIQQQQQQ', data, offset + i * size)
        if kind == 7:
            raise ValueError('TLS is unsupported by this bundle')
        if kind == 2:
            dynamic = True
        if kind == 3:
            if interpreter is not None or start + file_size > len(data):
                raise ValueError('invalid ELF interpreter segment')
            interpreter = data[start:start + file_size]
            if interpreter != b'/bin/scarlet-ld\0':
                raise ValueError('Player must use the native /bin/scarlet-ld interpreter')
        if kind == 1:
            if file_size > memory_size or start + file_size > len(data):
                raise ValueError('invalid ELF load segment')
            entry_ok |= bool(flags & 1 and address <= entry < address + memory_size)
    if not entry_ok:
        raise ValueError('ELF entry is outside executable load segments')
    if (dynamic or header[1] == 3) and interpreter is None:
        raise ValueError('dynamic Player requires /bin/scarlet-ld')
    digest = hashlib.sha256(data).hexdigest()
    expected = os.environ.get('EASYRPG_BUNDLE_SHA256')
    if expected and digest != expected.lower():
        raise ValueError('EASYRPG_BUNDLE_SHA256 does not match the Player binary')
    return data, digest


def build_source(repo, project):
    # Only recipe inputs are copied; never import game data, existing builds,
    # credentials, env.local.sh, or the repository's Git/cache directories.
    inputs = []
    for name in ('env.sh', 'fetch-sources.py', 'sources.lock.json', 'port', 'bundle'):
        source = repo / name
        for path in sorted(source.rglob('*')) if source.is_dir() else [source]:
            if path.is_file() and '__pycache__' not in path.parts and path.suffix != '.pyc' and path.name != '.DS_Store':
                inputs.append((path.relative_to(repo), path.read_bytes()))
    # Cache control changes need not discard the compiler's workspace. Their
    # contents still participate in build-cache.py's finished-artifact key.
    controls = {Path('bundle/build-player.py'), Path('bundle/build-cache.py')}
    recipe = [(relative, data) for relative, data in inputs if relative not in controls]
    identity = hashlib.sha256()
    for relative, data in recipe:
        identity.update(str(relative).encode() + b'\0' + hashlib.sha256(data).digest())
    cache = project / '.scarlet/cache/easyrpg-player'
    work = cache / identity.hexdigest()[:16]
    if not work.exists() and cache.is_dir():
        # Reuse an older workspace with exactly the same compiler recipe. A
        # missing/stale success stamp still requires a build; this only avoids
        # fetching all sources and throwing away existing compiler outputs.
        for candidate in sorted(cache.iterdir()):
            if not candidate.is_dir():
                continue
            paths = []
            for name in ('env.sh', 'fetch-sources.py', 'sources.lock.json', 'port', 'bundle'):
                source = candidate / name
                paths.extend(sorted(source.rglob('*')) if source.is_dir() else [source])
            existing = {path.relative_to(candidate): path.read_bytes() for path in paths
                        if path.is_file() and '__pycache__' not in path.parts
                        and path.suffix != '.pyc' and path.name != '.DS_Store'
                        and path.relative_to(candidate) not in controls}
            if existing == dict(recipe):
                work = candidate
                break
    work.mkdir(parents=True, exist_ok=True)
    for relative, data in inputs:
        destination = work / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists() or destination.read_bytes() != data:
            destination.write_bytes(data)
    config = os.environ.get('EASYRPG_BUNDLE_ENV', '')
    if config:
        config = str(Path(config).expanduser().resolve(strict=True))
    print(f'easyrpg-player bundle: build cache at {work}', file=sys.stderr, flush=True)
    subprocess.run(['bash', str(repo / 'bundle/build-source.sh'), str(work), config, str(project)], check=True)
    return work / 'dist/easyrpg-player'


def main():
    if sys.version_info < (3, 12):
        raise ValueError('Python 3.12+ is required; use the existing Scarlet development shell')
    if len(sys.argv) != 2:
        raise ValueError('usage: build-aarch64.sh OUTPUT (called by cargo-scarlet)')
    repo = Path(__file__).resolve().parent.parent
    output = Path(sys.argv[1]).absolute()
    supplied = os.environ.get('EASYRPG_BUNDLE_BINARY')
    binary = Path(supplied).expanduser().resolve(strict=True) if supplied else build_source(repo, Path.cwd())
    data, digest = validate_player(binary)
    if output.resolve() == binary.resolve():
        raise ValueError('bundle output must differ from the source Player')
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, prefix='.easyrpg-player-', delete=False) as staged:
            temporary = Path(staged.name)
            staged.write(data)
        temporary.chmod(0o755)
        temporary.replace(output)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()
    print(f'easyrpg-player bundle: staged {output} sha256={digest}', file=sys.stderr)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'easyrpg-player bundle: {error}', file=sys.stderr)
        sys.exit(1)
