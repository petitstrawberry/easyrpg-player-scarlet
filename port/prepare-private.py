#!/usr/bin/env python3
"""Export source-only native port material into a separate private checkout."""
import hashlib, json, pathlib, re, shutil, subprocess

root = pathlib.Path(__file__).resolve().parent.parent
dest = root / 'private-src/easyrpg-scarlet-native'
dest.mkdir(parents=True, exist_ok=True)

def copy(source, target=None):
    source = root / source
    target = dest / (target or source.relative_to(root))
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)

# Explicit source allowlist. No game directory, binary, VM, cache, built host helper,
# screenshot, or unrelated original working tree is exported.
suffixes = {'.py', '.sh', '.rs', '.c', '.h', '.cpp', '.cmake', '.toml', '.md', '.txt', '.spv', '.swift'}
for source in (root / 'port').rglob('*'):
    if source.is_file() and '__pycache__' not in source.parts and (
            source.suffix in suffixes or source.name in {'LICENSE', 'CMakeLists.txt'}):
        copy(source.relative_to(root))
for source in (root / 'deps/scarlet-ui-display').rglob('*'):
    if source.is_file(): copy(source.relative_to(root))
for source in (root / 'evidence/patches').glob('*.patch'):
    copy(source.relative_to(root))
    target = dest / source.relative_to(root)
    # The original local export checked reverse application. Fresh Git trees
    # also need an explicit creation mode for unified new-file diffs.
    data = re.sub(r'(diff --git a/[^\n]+ b/[^\n]+\n)(?=--- /dev/null\n)',
        r'\1new file mode 100644\n', target.read_text())
    target.write_text(data)
copy('deps/SOURCES.json')
copy('env.sh', 'docs/env.verified-mac.sh')

licenses = {
    'Player/COPYING': 'EasyRPG-Player-GPL-3.0.txt',
    'liblcf/COPYING': 'liblcf-MIT.txt',
    'SDL2/LICENSE.txt': 'SDL2-zlib.txt',
    'Scarlet/LICENSE': 'Scarlet-MIT.txt',
    'inih/LICENSE.txt': 'inih-BSD-3-Clause.txt',
    'deps/fmt/LICENSE': 'fmt-MIT.txt',
    'deps/zlib/LICENSE': 'zlib.txt',
    'deps/libpng/LICENSE': 'libpng.txt',
    'deps/pixman-0.44.2/COPYING': 'pixman.txt',
    'deps/libiconv-1.18/COPYING.LIB': 'libiconv-LGPL-2.1.txt',
    'deps/libm/LICENSE.txt': 'libm-MIT.txt',
    'deps/speexdsp-1.2.1/COPYING': 'SpeexDSP-BSD-3-Clause.txt',
    'deps/mpg123-1.33.7/COPYING': 'mpg123-LGPL-2.1.txt',
    'deps/scarlet-ui-display/LICENSE': 'ScarletUI-MIT.txt',
    'Scarlet/bundles/desktop/fs/share/fonts/MPLUS_FONTS_OFL.txt': 'MPLUS-OFL-1.1.txt',
}
for source, name in licenses.items(): copy(source, 'licenses/' + name)
llvm = pathlib.Path('/Users/petitstrawberry/Development/Rust/rust-scarlet/src/llvm-project')
shutil.copy2(llvm / 'LICENSE.TXT', dest / 'licenses/LLVM-Apache-2.0-with-exceptions.txt')

pins = json.loads((root / 'evidence/provenance.json').read_text())
manifest = {
    'git': [
        {'path': 'Scarlet', 'url': 'https://github.com/petitstrawberry/Scarlet.git', 'commit': pins['scarlet_base'], 'patch': 'scarlet-native.patch'},
        {'path': 'Player', 'url': 'https://github.com/EasyRPG/Player.git', 'commit': pins['sources']['Player'], 'patch': 'player-native.patch'},
        {'path': 'Player-scarlet-ui', 'url': 'https://github.com/EasyRPG/Player.git', 'commit': pins['sources']['Player'], 'patch': 'player-scarlet-ui.patch'},
        {'path': 'SDL2', 'url': 'https://github.com/libsdl-org/SDL.git', 'commit': pins['sources']['SDL2'], 'patch': 'sdl2-native.patch'},
        {'path': 'liblcf', 'url': 'https://github.com/EasyRPG/liblcf.git', 'commit': pins['sources']['liblcf'], 'patch': 'liblcf-native-iconv.patch'},
        {'path': 'inih', 'url': 'https://github.com/benhoyt/inih.git', 'commit': pins['sources']['inih']},
    ],
    'archives': [
        {'path': 'deps/pixman-0.44.2', 'url': 'https://cairographics.org/releases/pixman-0.44.2.tar.gz', 'sha256': '6349061ce1a338ab6952b92194d1b0377472244208d47ff25bef86fc71973466'},
        {'path': 'deps/libiconv-1.18', 'url': 'https://ftp.gnu.org/pub/gnu/libiconv/libiconv-1.18.tar.gz', 'sha256': '3b08f5f4f9b4eb82f151a7040bfd6fe6c6fb922efe4b1659c66ea933276965e8'},
        {'path': 'deps/libm', 'url': 'https://static.crates.io/crates/libm/libm-0.2.16.crate', 'sha256': 'b6d2cec3eae94f9f509c767b45932f1ada8350c4bdb85af2fcab4a3c14807981'},
    ],
    'external': {
        'ScarletUI': {'url': 'https://github.com/petitstrawberry/scarlet-ui.git', 'commit': 'e6e00f11c95de371057899ec05b7a832d04adc7f', 'note': 'Two display crates are included as MIT source; other native crates use the verified Scarlet project cache.'},
        'SGFX': {'url': 'https://github.com/petitstrawberry/sgfx.git', 'commit': '5ea41a0dfd6992bb1c0fce06c8e65425dc978140'},
        'LLVM': {'url': 'https://github.com/petitstrawberry/llvm-project.git', 'commit': '6865ecb3f8dc308df539210970b7f4008ea70309', 'env': 'EASYRPG_LLVM_SOURCE'},
        'Rust': {'url': 'https://github.com/petitstrawberry/rust.git', 'commit': 'a5a166ab0ba10eaad36eb90d1e4af26eadfdec0c'},
    },
}
for name, patch in [('zlib', None), ('libpng', None), ('fmt', 'fmt-no-wide.patch')]:
    data = json.loads((root / 'deps/SOURCES.json').read_text())[name]
    entry = {'path': 'deps/' + name, 'url': data['url'], 'commit': data['commit']}
    if patch: entry['patch'] = patch
    manifest['git'].append(entry)
for name in ['speexdsp','mpg123']:
    data=json.loads((root/'deps/SOURCES.json').read_text())[name]
    manifest['archives'].append({'path':f"deps/{name}-{data['version']}",
        'url':data['url'],'sha256':data['sha256']})
(dest / 'sources.lock.json').write_text(json.dumps(manifest, indent=2) + '\n')

# Keep export auditing local; this file is not part of the remote repository.
if (dest / '.git').exists():
    names = subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard'],cwd=dest,text=True)
    files = [dest/name for name in set(names.splitlines())]
else:
    files = [p for p in dest.rglob('*') if p.is_file() and '.git' not in p.parts]
(root / 'evidence/private-source-export.json').write_text(json.dumps({
    'directory': str(dest), 'files': len(files), 'total_bytes': sum(p.stat().st_size for p in files),
    'sha256': {str(p.relative_to(dest)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
    'game_data_exported': False, 'VM_or_build_artifacts_exported': False,
    'SPIRV_note': 'Only the two small pre-existing cube shader inputs used by the saved interoperability probe are retained.'
}, indent=2) + '\n')
print(dest)
