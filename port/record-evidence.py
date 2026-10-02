#!/usr/bin/env python3
"""Record local prototype inputs and reviewable diffs; never edit source checkouts."""
import difflib, hashlib, json, re, subprocess
from pathlib import Path
root = Path(__file__).resolve().parent.parent
original = Path('/Users/petitstrawberry/Development/Rust/Scarlet')
base = '3cb005eaf2d7d402b29ea5a38e394e681fa9f7ce'
patches = root/'evidence/patches'
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def diff(path, before, after):
    header = f'diff --git a/{path} b/{path}\n'
    return header + ''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                           fromfile=f'a/{path}' if before else '/dev/null', tofile=f'b/{path}'))
paths = set(re.findall(r'^\+\+\+ b/(.+)$', (patches/'scarlet-native.patch').read_text(), re.M))
paths.update(['user/lib/scarlet-libc/include/math.h', 'user/lib/scarlet-libc/src/algorithms.rs',
              'user/lib/scarlet-libc/src/descriptor.rs', 'user/lib/scarlet-libc/include/bits/types/mbstate_t.h',
              'user/lib/scarlet-os/src/ipc.rs'])
paths.update('user/lib/scarlet-libc/'+p for p in ['Cargo.toml','Cargo.lock','src/lib.rs','src/path.rs','src/directory.rs',
             'src/stat.rs','src/math.rs','src/formatting.rs','src/stdio.rs','include/locale.h','include/stdlib.h','include/stdio.h',
             'include/time.h','include/string.h','include/ctype.h','include/errno.h','include/unistd.h','include/dirent.h',
             'include/fcntl.h','include/sys/stat.h','include/sys/statvfs.h','include/setjmp.h','include/bits/llvm-libc/jmp_buf.h'])
scarlet_diff = []
for path in sorted(paths):
    result = subprocess.run(['git','-C',str(original),'show',f'{base}:{path}'],capture_output=True)
    before = result.stdout.decode() if result.returncode == 0 else ''
    after = (root/'Scarlet'/path).read_text()
    if before != after: scarlet_diff.append(diff(path,before,after))
(patches/'scarlet-native.patch').write_text(''.join(scarlet_diff))
sdl_diff = subprocess.check_output(['git','-C',str(root/'SDL2'),'diff','--no-ext-diff','HEAD'],text=True)
untracked = subprocess.check_output(['git','-C',str(root/'SDL2'),'ls-files','--others','--exclude-standard'],text=True)
for path in untracked.splitlines():
    if path.endswith(('.c','.h')): sdl_diff += diff(path,'',(root/'SDL2'/path).read_text())
(patches/'sdl2-native.patch').write_text(sdl_diff)
for repository, patch in [('Player','player-native.patch'),('deps/fmt','fmt-no-wide.patch'),('liblcf','liblcf-native-iconv.patch')]:
    data=subprocess.check_output(['git','-C',str(root/repository),'diff','--no-ext-diff','HEAD'],text=True)
    (patches/patch).write_text(data)
    subprocess.run(['git','apply','--reverse','--check',str(patches/patch)],cwd=root/repository,check=True)
for repository, patch in [('Scarlet','scarlet-native.patch'),('SDL2','sdl2-native.patch')]:
    subprocess.run(['git','apply','--reverse','--check',str(patches/patch)],cwd=root/repository,check=True)

for name, result in [('native-cxx','qemu-cxx-game-runtime'),('native-sws','qemu-sdl-current')]:
    path = root/'evidence'/name/'result.json'
    report = json.loads(path.read_text())
    guest = json.loads((root/'evidence'/result/'result.json').read_text())
    assert guest['result'] == 'PASS'
    report['guest_execution'] = 'PASS'
    report['guest_result'] = str(Path('evidence')/result/'result.json')
    path.write_text(json.dumps(report,indent=2)+'\n')

inputs = [root/'sysroot/lib'/name for name in ['libSDL2.a','libsws_client_c.a','libscarlet_c.a','libscarlet_float.a','libc++.a',
          'libscarlet_compat.a','liblcf.a','libiconv.a','libinih.a','libpng.a','libz.a','libpixman-1.a','libfmt.a','scarlet-main.o']]
inputs += [root/'port'/name for name in ['strtofloat.cpp','vulkan-probe/main.rs','vulkan-probe/vulkan_cube.rs',
                                      'vulkan-probe/shaders/cube.vert.spv','vulkan-probe/shaders/cube.frag.spv',
                                      'build-libcxx.sh','build-float.sh','reproduce-gpu.sh','reproduce-cxx.sh']]
inputs += list(patches.glob('*.patch'))
inputs += [root/'port'/name for name in ['build-compat.sh','build-player.sh','build-pixman.sh','pixman-cross.py',
          'complete-libcxx.py','native-locale.c','native-format.cpp','native-cxxabi.c','native-main.c',
          'reproduce-player.sh','guest-player-init.rs','check-player-qemu.py','mark-player.py','build-iconv.sh',
          'reproduce-game.sh','guest-game-init.rs','check-game-qemu.py','mark-fixture.py',
          'reproduce-yume.sh','guest-yume-init.rs','check-yume-qemu.py','run-qemu-nfc.py',
          'fixture/fixture-tool.cpp','fixture/assets.py','fixture/LICENSE']]
artifacts = {str(p.relative_to(root)):sha(p) for p in inputs}
gpu_result = json.loads((root/'evidence/qemu-gpu-final/display-result.json').read_text())
sdl_result = json.loads((root/'evidence/qemu-sdl-current/display-input-result.json').read_text())
player=json.loads((root/'evidence/qemu-player-game-runtime/display-result.json').read_text())
assert player['result']=='PASS'
assert player['Player_sha256']==sha(root/'evidence/native-player/easyrpg-player')
player_path=root/'evidence/native-player/result.json'
player_binary=json.loads(player_path.read_text())
assert player_binary['binary_sha256']==sha(root/'evidence/native-player/easyrpg-player')
player_binary['guest_execution']='PASS'
player_binary['guest_result']='evidence/qemu-player-game-runtime/display-result.json'
player_path.write_text(json.dumps(player_binary,indent=2)+'\n')
summary = {'scarlet_base':base,'artifacts_sha256':artifacts,'previous_gpu':gpu_result,'previous_software_sdl':sdl_result,
           'cxx_guest':json.loads((root/'evidence/qemu-cxx-game-runtime/result.json').read_text()),
           'Player_built':True,'Player_executed':True,'Player':player,'Player_binary_sha256':player_binary['binary_sha256'],
           'header_checks':(root/'evidence/headers-current.log').read_text().strip(),
           'patch_reverse_apply_check':'PASS'}
summary['fixture']=json.loads((root/'evidence/qemu-game-verified/display-result.json').read_text())
assert summary['fixture']['result']=='PASS' and summary['fixture']['Player_sha256']==player_binary['binary_sha256']
for yume in ['qemu-yume-verified','qemu-yume-intro']:
    path=root/'evidence'/yume/'display-result.json'
    if path.exists():
        proof=json.loads(path.read_text())
        if proof.get('result')=='PASS' and proof.get('Player_sha256')==player_binary['binary_sha256']:
            summary['yume']=proof;summary['yume_evidence']=str(path.relative_to(root));break
(root/'evidence/native-progress.json').write_text(json.dumps(summary,indent=2)+'\n')
# Preserve earlier SDL/GPU provenance: those binaries were tested against the
# prior runtime and must not be attributed to today's rebuilt archives.

cache = original/'projects/aarch64-limine-full/.scarlet/cache/target/774b428ec77818cc'
native = cache/'aarch64-unknown-scarlet/release/deps'
crates = [*native.glob('*.rlib'),*cache.glob('release/deps/libthiserror_impl-*.dylib')]
gpu = {'scope':'Native Vulkan/SGFX image interop; no SDL 2D GPU renderer or native KHR_surface',
       'result':gpu_result,'vulkan_sgfx_source_rev':'49fa00da35a6ea416c99207b49ba7aee480d6985',
       'cached_crates_sha256':{str(p):sha(p) for p in crates},
       'binary_sha256':sha(root/'evidence/native-gpu/sdl-gpu-probe'),
       'sources_sha256':{str(p.relative_to(root)):sha(p) for p in inputs if 'vulkan-probe' in str(p)}}
dependencies = (root/'evidence/native-float/dependencies.d').read_text().replace('\\\n','').split(':',1)[1].split()
headers = [root/Path(p) if not Path(p).is_absolute() else Path(p) for p in dependencies]
floating = {'scope':'LLVM parser compiled for native AArch64 C ABI, including IEEE binary128',
            'llvm_repository_rev':subprocess.check_output(['git','-C','/Users/petitstrawberry/Development/Rust/rust-scarlet','rev-parse','HEAD'],text=True).strip(),
            'inputs_sha256':{str(p):sha(p) for p in headers},'archive_sha256':sha(root/'sysroot/lib/libscarlet_float.a')}
(root/'evidence/native-float/provenance.json').write_text(json.dumps(floating,indent=2)+'\n')
print('Recorded hashes, native outcomes, and reverse-apply-checked patches.')
