#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Record exact tested native inputs for the standard ScarletUI Window adapter."""
import hashlib, json, pathlib, subprocess

root = pathlib.Path(__file__).resolve().parent.parent
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
binary = root / 'evidence/native-player-ui/easyrpg-player'
native_path = root / 'evidence/native-player-ui/result.json'
native = json.loads(native_path.read_text())
assert native['binary_sha256'] == sha(binary)
assert native['elf']['osabi'] == 83 and not native['elf']['needed']
assert not native['elf']['interpreter'] and not native['elf']['tls']
proofs = {}
for name in ['qemu-yume-ui-corner-order', 'qemu-yume-ui-corner-order-cpu']:
    directory = root / 'evidence' / name
    report = json.loads((directory / 'display-result.json').read_text())
    assert report['result'] == 'PASS' and report['Player_sha256'] == sha(binary)
    for flag in ['fullscreen_toggle_verified', 'standard_window_frame_verified',
                 'titlebar_maximize_restore_verified', 'rounded_transparent_corners_verified',
                 'rounded_silhouette_and_continuous_border_verified']:
        assert report[flag], (name, flag)
    assert report['application_title_verified'] == 'ゆめにっき - EasyRPG Player'
    for capture in report['captures']:
        assert sha(directory / capture['file']) == capture['sha256']
    guest = {}
    with (directory / 'initramfs.cpio').open('rb') as archive:
        while True:
            header = archive.read(110)
            assert header[:6] == b'070701'
            fields = [int(header[6+8*i:14+8*i], 16) for i in range(13)]
            size, name_size = fields[6], fields[11]
            entry = archive.read(name_size).rstrip(b'\0').decode()
            archive.seek((-(110+name_size)) % 4, 1)
            if entry in ['init', 'bin/scarlet-ld', 'bin/sws', 'bin/easyrpg-player',
                         'bin/yume-test-init', 'bin/fixture-tool', 'share/fonts/Mplus1-Regular.ttf',
                         'share/fonts/MPLUS_FONTS_OFL.txt']:
                guest[entry] = hashlib.sha256(archive.read(size)).hexdigest()
            else: archive.seek(size, 1)
            archive.seek((-size) % 4, 1)
            if entry == 'TRAILER!!!': break
    assert guest['bin/easyrpg-player'] == sha(binary)
    assert guest['share/fonts/Mplus1-Regular.ttf'] == sha(root / 'Scarlet/bundles/desktop/fs/share/fonts/Mplus1-Regular.ttf')
    proofs[name] = {'report': str((directory / 'display-result.json').relative_to(root)),
        'report_sha256': sha(directory / 'display-result.json'), 'serial_sha256': sha(directory / 'serial.log'),
        'qemu': report['qemu'], 'renderer': report['renderer'], 'save_summaries': report['save_summaries'],
        'guest_inputs_sha256': guest, 'captures': report['captures'],
        'fullscreen_toggle_verified': report['fullscreen_toggle_verified'],
        'titlebar_close_verified': report['titlebar_close_verified']}

gpu = json.loads((root / 'evidence/qemu-yume-ui-corner-order/display-result.json').read_text())
assert gpu['titlebar_close_verified'] and len(gpu['save_summaries']) == 2
assert all([s['map'], s['x'], s['y'], s['actors']] == [3,12,6,1] for s in gpu['save_summaries'])
player = root / 'Player-scarlet-ui'
patch = subprocess.check_output(['git', 'diff', '--no-ext-diff', 'HEAD'], cwd=player, text=True)
import difflib
for name in subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard'], cwd=player, text=True).splitlines():
    if name.endswith(('.cpp','.h')):
        patch += f'diff --git a/{name} b/{name}\nnew file mode 100644\n'
        patch += ''.join(difflib.unified_diff([], (player/name).read_text().splitlines(True),
            fromfile='/dev/null', tofile=f'b/{name}'))
patch_path = root / 'evidence/patches/player-scarlet-ui.patch'
patch_path.write_text(patch)
subprocess.run(['git','apply','--reverse','--check',str(patch_path)],cwd=player,check=True)
native['guest_execution'] = 'PASS'
native['guest_result'] = 'evidence/qemu-yume-ui-corner-order/display-result.json'
native['cpu_fallback_result'] = 'evidence/qemu-yume-ui-corner-order-cpu/display-result.json'
native['standard_chrome'] = 'Window<Spacer>, M PLUS application title, radius 10, transparent SWS surface, rounded clipping'
native_path.write_text(json.dumps(native,indent=2) + '\n')
scripts = ['scarlet-ui/bridge.rs', 'check-yume-ui-qemu.py', 'reproduce-yume-ui.sh',
           'build-player-ui.sh', 'record-ui-integration.py', 'SCARLETUI-NATIVE.md', 'window-corners.py']
summary = {'result': 'PASS', 'Player_sha256': sha(binary), 'native_elf': native['elf'],
    'ScarletUI_base': 'e6e00f11c95de371057899ec05b7a832d04adc7f',
    'window': {'component': 'ScarletUI Window<Spacer>', 'content': [640,480],
        'outer': [642,513], 'title': 'ゆめにっき - EasyRPG Player', 'corner_radius': 10,
        'transparent_surface': True, 'rounded_clip': True,
        'paint_order': 'background, clip, children and game, border overlay, pop clip',
        'rounded_silhouette_and_continuous_border_verified': True},
    'proofs': proofs, 'kernel_sha256': sha(root/'evidence/guest-sws-kernel'),
    'source_sha256': {f'port/{name}': sha(root/'port'/name) for name in scripts},
    'native_inputs_sha256': native['native_inputs_sha256'],
    'original_software_Player_sha256': sha(root/'evidence/native-player/easyrpg-player'),
    'limits': ['audio disabled', 'game rendering remains CPU pixman',
        'virtual GPU only; real hardware throughput unverified',
        'Player process restart verified; OS reboot persistence unverified',
        'SWS platform title metadata setter remains a no-op; visible standard UI title updates correctly'],
    'public_push': False, 'system_configuration_changes': False}
regression = json.loads((root/'evidence/corner-regression-before.json').read_text())
assert len(regression['checks']) == 2
assert all(value['observed_result'] == 'FAIL' for value in regression['checks'].values())
summary['corner_regression_before_fix'] = regression
assert summary['original_software_Player_sha256'] == '116d4a2b6427a8b61a3549e7520c288fd1540034a3034fb6b3aa5a126bee85b5'
(root/'evidence/native-ui-integration-progress.json').write_text(json.dumps(summary,indent=2) + '\n')
print(json.dumps({'result':'PASS','Player_sha256':sha(binary),
    'runs': {name: data['qemu'] for name,data in proofs.items()}},indent=2))
