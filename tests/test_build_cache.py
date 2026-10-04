#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise the real source adapter with a counted, compiler-free build fixture."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import runpy


REPO = Path(__file__).resolve().parents[1]


class SourceCacheTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.work = self.root / 'work'
        self.work.mkdir()
        shutil.copytree(REPO / 'bundle', self.work / 'bundle')
        (self.work / 'port').mkdir()
        (self.work / 'build-support').mkdir()
        (self.work / 'sources.lock.json').write_text(json.dumps({'git': [], 'archives': []}))
        tools = self.root / 'toolchain/bin'
        tools.mkdir(parents=True)
        for name in ('cargo', 'rustc', 'cmake', 'ninja', 'meson', 'make',
                     'llvm-ar', 'llvm-nm', 'llvm-ranlib', 'llvm-strip', 'ld.lld'):
            (tools / name).write_text('#!/bin/sh\nexit 0\n')
            (tools / name).chmod(0o755)
        (tools / 'python3').symlink_to(sys.executable)
        (tools / 'git').symlink_to(shutil.which('git'))
        self.runtime = self.root / 'toolchain/lib/rustlib/aarch64-unknown-scarlet/lib'
        self.runtime.mkdir(parents=True)
        (self.runtime / 'libstd.rlib').write_bytes(b'runtime-1')
        self.bridge = self.work / 'port/scarlet-ui'
        self.bridge.mkdir()
        (self.bridge / 'Cargo.toml').write_text('[package]\nname = "bridge"\nversion = "0.1.0"\n')
        (self.bridge / 'Cargo.lock').write_text('# dependency-lock-1\n')
        llvm = self.root / 'llvm'
        (llvm / 'runtimes').mkdir(parents=True)
        (llvm / 'runtimes/CMakeLists.txt').write_text('llvm-1')
        subprocess.run(['git', 'init', '-q', str(llvm)], check=True)
        subprocess.run(['git', '-C', str(llvm), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(llvm), '-c', 'user.name=Cache Test',
                        '-c', 'user.email=cache@example.invalid', 'commit', '-qm', 'fixture'], check=True)
        self.environment = dict(os.environ, SCARLET_RUST_TOOLCHAIN=str(self.root / 'toolchain'),
                                SCARLET_PROBE_CC=str(tools / 'clang'), EASYRPG_LLVM_SOURCE=str(llvm))
        for name in ('EASYRPG_BUNDLE_REBUILD', 'EASYRPG_BUNDLE_SHA256', 'EASYRPG_UNIFIED_SOURCE'):
            self.environment.pop(name, None)
        (tools / 'clang').write_text('#!/bin/sh\nexit 0\n')
        (tools / 'clang').chmod(0o755)
        (self.work / 'env.sh').write_text('export PATH="$SCARLET_RUST_TOOLCHAIN/bin:$PATH"\n'
                                        'export CARGO_HOME="$PWD/cargo-home" CARGO_TARGET_DIR="$PWD/target"\n'
                                        'mkdir -p build-support\n')
        (self.work / 'fetch-sources.py').write_text(
            'from pathlib import Path\np=Path("build-support/fetch-count")\n'
            'p.write_text(str(int(p.read_text())+1 if p.exists() else 1))\n')
        binary = bytearray(120)
        struct.pack_into('<16sHHIQQQIHHHHHH', binary, 0,
                         b'\x7fELF\x02\x01\x01\x53' + bytes(8),
                         2, 183, 1, 0x400000, 64, 0, 0, 64, 56, 1, 0, 0, 0)
        struct.pack_into('<IIQQQQQQ', binary, 64, 1, 5, 0, 0x400000, 0, 120, 120, 4096)
        (self.work / 'port/player.elf').write_bytes(binary)
        (self.work / 'port/build-player.sh').write_text(
            '#!/bin/bash\nset -eu\n'
            'count=0; if [[ -f build-support/build-count ]]; then count=$(cat build-support/build-count); fi\n'
            'echo "$((count+1))" > build-support/build-count\n'
            'if [[ -f port/fail ]]; then exit 9; fi\n'
            'mkdir -p dist; cp port/player.elf dist/easyrpg-player\n'
            'if [[ -f port/change-input ]]; then echo changed >> port/scarlet-ui/Cargo.lock; fi\n')

    def run_build(self, *, fail=False, config='', **environment):
        result = subprocess.run(['bash', str(self.work / 'bundle/build-source.sh'),
                                 str(self.work), config, str(self.root / 'project')],
                                env=dict(self.environment, **environment), capture_output=True, text=True)
        self.assertEqual(result.returncode != 0, fail, result.stdout + result.stderr)
        return result

    def count(self, name='build'):
        return int((self.work / f'build-support/{name}-count').read_text())

    def test_repeat_skips_build_and_fetch(self):
        self.run_build()
        result = self.run_build()
        self.assertIn('using cached Player', result.stderr)
        self.assertEqual(self.count(), 1)
        self.assertEqual(self.count('fetch'), 1)

    def test_changed_recipe_and_flags_rebuild(self):
        self.run_build()
        (self.work / 'port/new-input').write_text('changed')
        self.run_build()
        self.run_build(CXXFLAGS='-O1')
        self.assertEqual(self.count(), 3)

    def test_bridge_lock_and_target_runtime_changes_rebuild(self):
        self.run_build()
        (self.bridge / 'Cargo.lock').write_text('# dependency-lock-2\n')
        self.run_build()
        (self.runtime / 'libstd.rlib').write_bytes(b'runtime-2')
        self.run_build()
        self.assertEqual(self.count(), 3)

    def test_llvm_source_change_rebuilds(self):
        self.run_build()
        Path(self.environment['EASYRPG_LLVM_SOURCE'], 'runtimes/CMakeLists.txt').write_text('llvm-2')
        self.run_build()
        self.assertEqual(self.count(), 2)

    def test_compiler_and_archive_changes_rebuild(self):
        archive = self.work / 'archive'
        archive.mkdir()
        (archive / 'source.c').write_text('source-1')
        (self.work / 'sources.lock.json').write_text(json.dumps({
            'git': [], 'archives': [{'path': 'archive'}]}))
        self.run_build()
        (archive / 'source.c').write_text('source-2')
        self.run_build()
        compiler = Path(self.environment['SCARLET_PROBE_CC'])
        compiler.write_text('#!/bin/sh\n# compiler-2\nexit 0\n')
        self.run_build()
        self.assertEqual(self.count(), 3)

    def test_zlib_generated_header_rename_does_not_invalidate(self):
        source = self.work / 'deps/zlib'
        source.mkdir(parents=True)
        (source / 'zconf.h').write_text('shipped header')
        (source / 'zconf.h.cmakein').write_text('actual CMake input')
        (source / '.gitignore').write_text('zconf.h.included\n')
        subprocess.run(['git', 'init', '-q', str(source)], check=True)
        subprocess.run(['git', '-C', str(source), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(source), '-c', 'user.name=Cache Test',
                        '-c', 'user.email=cache@example.invalid', 'commit', '-qm', 'fixture'], check=True)
        (self.work / 'sources.lock.json').write_text(json.dumps({
            'git': [{'path': 'deps/zlib'}], 'archives': []}))
        build = self.work / 'port/build-player.sh'
        build.write_text(build.read_text() +
                         '\nif [[ -f deps/zlib/zconf.h ]]; then mv deps/zlib/zconf.h deps/zlib/zconf.h.included; fi\n')
        self.run_build()
        self.assertTrue((self.work / 'dist/build-cache.json').exists())
        self.run_build()
        self.assertEqual(self.count(), 1)
        (source / 'zconf.h.cmakein').write_text('changed CMake input')
        self.run_build()
        self.assertEqual(self.count(), 2)

    def test_control_update_reuses_workspace_but_checks_success_stamp(self):
        project = self.root / 'project'
        old = project / '.scarlet/cache/easyrpg-player/old-workspace-key'
        old.mkdir(parents=True)
        for name in ('env.sh', 'fetch-sources.py', 'sources.lock.json', 'port', 'bundle'):
            source = self.work / name
            if source.is_dir():
                shutil.copytree(source, old / name)
            else:
                shutil.copy2(source, old / name)
        control = self.work / 'bundle/build-cache.py'
        control.write_text(control.read_text() + '\n# updated cache control\n')
        build_source = runpy.run_path(str(REPO / 'bundle/build-player.py'))['build_source']
        with patch.dict(os.environ, self.environment, clear=True):
            binary = build_source(self.work, project)
            self.assertEqual(binary, old / 'dist/easyrpg-player')
            build_source(self.work, project)
            self.assertEqual((old / 'build-support/build-count').read_text().strip(), '1')
            control.write_text(control.read_text() + '\n# another control update\n')
            build_source(self.work, project)
            self.assertEqual((old / 'build-support/build-count').read_text().strip(), '2')
            (self.work / 'port/new-input').write_text('compiler recipe change')
            self.assertEqual(build_source(self.work, project), binary)
            self.assertEqual((old / 'build-support/build-count').read_text().strip(), '3')
            self.assertEqual((old / 'port/new-input').read_text(), 'compiler recipe change')

    def test_corrupt_missing_binary_and_stamp_rebuild(self):
        self.run_build()
        (self.work / 'dist/easyrpg-player').write_bytes(b'corrupt')
        self.run_build()
        (self.work / 'dist/easyrpg-player').unlink()
        self.run_build()
        (self.work / 'dist/build-cache.json').write_text('{invalid')
        self.run_build()
        self.assertEqual(self.count(), 4)

    def test_failed_rebuild_drops_success_stamp(self):
        self.run_build()
        (self.work / 'port/fail').touch()
        self.run_build(fail=True)
        self.assertFalse((self.work / 'dist/build-cache.json').exists())
        (self.work / 'port/fail').unlink()
        self.run_build()
        self.assertEqual(self.count(), 3)

    def test_mid_build_input_change_is_not_cached(self):
        (self.work / 'port/change-input').touch()
        self.run_build()
        self.assertFalse((self.work / 'dist/build-cache.json').exists())

    def test_force_and_environment_file(self):
        config = self.root / 'build-env.sh'
        config.write_text('export CXXFLAGS=-O1\n')
        self.run_build(config=str(config))
        self.run_build(config=str(config), EASYRPG_BUNDLE_REBUILD='1')
        self.run_build(config=str(config))
        self.assertEqual(self.count(), 2)
        config.write_text('export CXXFLAGS=-O2\n')
        self.run_build(config=str(config))
        self.assertEqual(self.count(), 3)


if __name__ == '__main__':
    unittest.main()
