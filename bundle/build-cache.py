#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Cache the finished Player against the inputs used by the source build."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile


ROOT = Path.cwd()
PLAYER = ROOT / 'dist/easyrpg-player'
STAMP = ROOT / 'dist/build-cache.json'


def input_key(config=''):
    digest = hashlib.sha256(b'easyrpg-build-cache-v1\0')

    def value(label, data):
        digest.update(label.encode() + b'\0' + hashlib.sha256(data).digest())

    def file(label, path):
        path = Path(path)
        value(label, path.read_bytes() if path.is_file() else b'<missing>')

    def tree(label, path):
        path = Path(path)
        value(label, str(path.resolve()).encode())
        for child in sorted(path.rglob('*')):
            if child.is_file() and '__pycache__' not in child.parts and child.suffix != '.pyc' and child.name != '.DS_Store':
                file(label + '/' + str(child.relative_to(path)), child)

    def git_tree(label, path, scopes=('.',)):
        path = Path(path)
        value(label, str(path.resolve()).encode())
        if not path.is_dir():
            value(label + '/missing', b'')
            return
        def git(*args):
            return subprocess.check_output(['git', '-C', str(path), *args], stderr=subprocess.DEVNULL)
        try:
            revision = git('rev-parse', 'HEAD')
        except subprocess.CalledProcessError:
            tree(label + '/files', path)
            return
        value(label + '/revision', revision)
        value(label + '/changes', git('diff', '--binary', 'HEAD', '--', *scopes))
        for name in sorted(git('ls-files', '--others', '--exclude-standard', '-z', '--', *scopes).split(b'\0')):
            if name:
                relative = os.fsdecode(name)
                file(label + '/' + relative, path / relative)

    for name in ('env.sh', 'fetch-sources.py', 'sources.lock.json'):
        file('recipe/' + name, ROOT / name)
    for name in ('port', 'bundle'):
        tree('recipe/' + name, ROOT / name)
    if config:
        file('configuration/' + str(Path(config).resolve()), config)
    # Runtime UI/audio selection and cache controls do not affect the executable.
    ignored = {'EASYRPG_UI', 'EASYRPG_AUDIO', 'EASYRPG_CACHE_KEY', 'EASYRPG_BUNDLE_REBUILD',
               'EASYRPG_BUNDLE_SHA256', 'EASYRPG_BUNDLE_BINARY'}
    flags = {'CC', 'CXX', 'AR', 'LD', 'CFLAGS', 'CXXFLAGS', 'CPPFLAGS', 'LDFLAGS',
             'CMAKE_PREFIX_PATH', 'PKG_CONFIG_PATH', 'SOURCE_DATE_EPOCH'}
    for name, content in sorted(os.environ.items()):
        if name not in ignored and (name.startswith(('EASYRPG_', 'SCARLET_', 'CARGO_', 'RUST')) or name in flags):
            value('environment/' + name, content.encode())
    for name in ('python3', 'git', 'cargo', 'rustc', 'cmake', 'ninja', 'meson',
                 'make', 'llvm-ar', 'llvm-nm', 'llvm-ranlib', 'llvm-strip', 'ld.lld'):
        executable = shutil.which(name)
        if executable is None:
            raise ValueError('Missing build tool: ' + name)
        executable = Path(executable).resolve()
        value('tool/' + name + '/path', str(executable).encode())
        file('tool/' + name, executable)
    compiler = Path(os.environ['SCARLET_PROBE_CC']).resolve()
    value('compiler/path', str(compiler).encode())
    file('compiler', compiler)
    resource = subprocess.check_output([str(compiler), '-print-resource-dir'], text=True).strip()
    if resource:
        tree('compiler-headers', Path(resource) / 'include')
    tree('rust-target', Path(os.environ['SCARLET_RUST_TOOLCHAIN']) / 'lib/rustlib/aarch64-unknown-scarlet')
    file('cargo-configuration', ROOT / 'cargo-home/config')
    file('cargo-configuration-toml', ROOT / 'cargo-home/config.toml')
    native = Path(os.environ['EASYRPG_EXISTING_PROJECT']) / '.scarlet/cache/target/774b428ec77818cc'
    for directory in (native / 'aarch64-unknown-scarlet/release/deps', native / 'release/deps'):
        value('native-cache/' + str(directory), b'')
        for library in sorted(directory.iterdir()) if directory.is_dir() else ():
            if library.suffix in ('.rlib', '.a', '.so', '.dylib'):
                file('native/' + str(library), library)
    manifest = json.loads((ROOT / 'sources.lock.json').read_text())
    for source in manifest['git']:
        # zlib's CMake recipe renames the shipped zconf.h to zconf.h.included
        # and generates its own header from zconf.h.cmakein. It is not an input
        # to this CMake build; counting its removal prevents the first cache hit.
        scopes = ('.', ':!zconf.h') if source['path'] == 'deps/zlib' else ('.',)
        git_tree('source/' + source['path'], ROOT / source['path'], scopes)
    for path in (ROOT / 'Scarlet/user/lib/scarlet-libc/Cargo.lock',
                 ROOT / 'Scarlet/user/lib/sws-client-c/Cargo.lock'):
        file('rust-dependency-lock/' + str(path.relative_to(ROOT)), path)
    for source in manifest['archives']:
        tree('archive/' + source['path'], ROOT / source['path'])
    llvm = os.environ.get('EASYRPG_LLVM_SOURCE')
    if llvm:
        git_tree('llvm', llvm, ('libc', 'libcxx', 'libcxxabi', 'runtimes', 'cmake', 'llvm/cmake', 'llvm/include'))
    if os.environ.get('EASYRPG_UNIFIED_SOURCE'):
        git_tree('player-override', os.environ['EASYRPG_UNIFIED_SOURCE'])
    return digest.hexdigest()


def hit(key):
    try:
        stamp = json.loads(STAMP.read_text())
        return stamp['key'] == key and stamp['sha256'] == hashlib.sha256(PLAYER.read_bytes()).hexdigest()
    except (OSError, ValueError, KeyError, TypeError):
        return False


def record(key):
    validate = runpy.run_path(str(Path(__file__).with_name('build-player.py')))['validate_player']
    _, digest = validate(PLAYER)
    STAMP.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', dir=STAMP.parent, prefix='.build-cache-', delete=False) as output:
            temporary = Path(output.name)
            json.dump({'key': key, 'sha256': digest}, output)
            output.write('\n')
        temporary.replace(STAMP)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


if __name__ == '__main__':
    operation, *arguments = sys.argv[1:]
    if operation == 'key':
        print(input_key(*arguments))
    elif operation == 'hit':
        sys.exit(0 if hit(*arguments) else 1)
    elif operation == 'record':
        record(*arguments)
    else:
        raise SystemExit('expected key, hit or record')
