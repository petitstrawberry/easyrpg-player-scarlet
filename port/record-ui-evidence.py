#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Reviewable diffs and native display evidence; preserve previous SDL results."""
import difflib,hashlib,json,pathlib,subprocess
root=pathlib.Path(__file__).resolve().parent.parent
patches=root/'evidence/patches'
base=pathlib.Path('/Users/petitstrawberry/Development/Rust/Scarlet/projects/aarch64-limine-full/.scarlet/cache/cargo-home/git/checkouts/scarlet-ui-b8b83eab06c87bc0/e6e00f1/crates/scarlet-ui-renderer-sgfx')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def diff(path,before,after):
    return f'diff --git a/{path} b/{path}\n'+''.join(difflib.unified_diff(
        before.splitlines(True),after.splitlines(True),fromfile=f'a/{path}'if before else'/dev/null',tofile=f'b/{path}'))
overlay=root/'deps/scarlet-ui-display/renderer'
ui_patch=''.join(diff(path,(base/path).read_text()if(base/path).exists()else'',(overlay/path).read_text())
    for path in ['src/lib.rs','src/lowering.rs','src/scaled_buffer.rs'])
patch_path=patches/'scarlet-ui-scaled-buffer.patch';patch_path.write_text(ui_patch)
subprocess.run(['git','apply','--reverse','--check',str(patch_path)],cwd=overlay,check=True)
player=root/'Player-scarlet-ui'
player_patch=subprocess.check_output(['git','diff','--no-ext-diff','HEAD'],cwd=player,text=True)
for path in subprocess.check_output(['git','ls-files','--others','--exclude-standard'],cwd=player,text=True).splitlines():
    if path.endswith(('.cpp','.h')):player_patch+=diff(path,'',(player/path).read_text())
player_path=patches/'player-scarlet-ui.patch';player_path.write_text(player_patch)
subprocess.run(['git','apply','--reverse','--check',str(player_path)],cwd=player,check=True)

binary=root/'evidence/native-player-ui/easyrpg-player'
reports={}
for run_name in ['qemu-yume-ui-final','qemu-yume-ui-cpu-exit']:
    folder=root/'evidence'/run_name;report=json.loads((folder/'display-result.json').read_text())
    assert report['result']=='PASS'and report['Player_sha256']==sha(binary)
    assert report['fullscreen_toggle_verified']
    for capture in report['captures']:assert sha(folder/capture['file'])==capture['sha256']
    # Hash the binaries actually packed into this run, not a mutable sysroot.
    archive=folder/'initramfs.cpio';guest_inputs={}
    with archive.open('rb')as f:
        while True:
            header=f.read(110)
            if not header:break
            assert header[:6]==b'070701'
            fields=[int(header[6+8*i:14+8*i],16)for i in range(13)]
            size,name_size=fields[6],fields[11]
            entry_name=f.read(name_size).rstrip(b'\0').decode()
            f.seek((-(110+name_size))%4,1)
            if entry_name in ['init','bin/scarlet-ld','bin/sws','bin/easyrpg-player','bin/yume-test-init','bin/fixture-tool']:
                guest_inputs[entry_name]=hashlib.sha256(f.read(size)).hexdigest()
            else:f.seek(size,1)
            f.seek((-size)%4,1)
            if entry_name=='TRAILER!!!':break
    assert guest_inputs['bin/easyrpg-player']==sha(binary)
    reports[run_name]={'report':str((folder/'display-result.json').relative_to(root)),
        'report_sha256':sha(folder/'display-result.json'),'serial_sha256':sha(folder/'serial.log'),
        'qemu':report['qemu'],'renderer':report['renderer'],'save_summaries':report['save_summaries'],
        'guest_inputs_sha256':guest_inputs,'kernel_sha256':sha(root/'evidence/guest-sws-kernel')}

native_path=root/'evidence/native-player-ui/result.json';native=json.loads(native_path.read_text())
native['guest_execution']='PASS';native['guest_result']='evidence/qemu-yume-ui-final/display-result.json'
native['cpu_fallback_result']='evidence/qemu-yume-ui-cpu-exit/display-result.json'
native['ScarletUI_overlay']='evidence/patches/scarlet-ui-scaled-buffer.patch'
native_path.write_text(json.dumps(native,indent=2)+'\n')
old=root/'evidence/native-player/easyrpg-player'
assert sha(old)=='116d4a2b6427a8b61a3549e7520c288fd1540034a3034fb6b3aa5a126bee85b5'
library=json.loads((root/'evidence/library-yume-ui.json').read_text())
delivered=root/'evidence/native-player-ui/yumenikki-scarletui-fullscreen.png'
captures=json.loads((root/'evidence/qemu-yume-ui-controlled/captures.json').read_text())
capture=next(c for c in captures if c['file']=='yume-new-game.png')
assert sha(delivered)==capture['sha256']
library['source_capture']=capture
library['source_result']='evidence/qemu-yume-ui-controlled/display-result.json'
library['source_Player_sha256']=json.loads((root/library['source_result']).read_text())['Player_sha256']
library['local_identity_verified']=subprocess.check_output(['/usr/bin/xattr','-p','user.library-file-id',str(delivered)],text=True).strip()==library['library_file_id']
assert library['local_identity_verified']
library['local_identity_helper']={'result':'PASS','note':'Library identity applied with the current helper using the absolute path; verified with xattr'}
(root/'evidence/library-yume-ui.json').write_text(json.dumps(library,indent=2)+'\n')

scripts=[root/'port'/name for name in ['build-player-ui.sh','mark-player-ui.py','reproduce-yume-ui.sh',
    'guest-yume-ui-init.rs','check-yume-ui-qemu.py','qemu-window.swift','png-pixels.py',
    'scarlet-ui/bridge.rs','SCARLETUI-NATIVE.md','record-ui-evidence.py']]
summary={'result':'PASS','Player_sha256':sha(binary),'Player_source_base':subprocess.check_output(['git','rev-parse','HEAD'],cwd=player,text=True).strip(),
    'Player_branch':'prototype/scarlet-ui','ScarletUI_base':'e6e00f11c95de371057899ec05b7a832d04adc7f',
    'original_software_Player_sha256':sha(old),'display':'ScarletUI platform/paint backends, SGFX nearest GPU scaling, SWS fullscreen',
    'game_source':[320,240],'guest_screen':[1280,800],'logical_viewport':[106.667,0,1066.667,800],
    'source_upload_bytes_per_frame':307200,'proofs':reports,
    'patches_sha256':{str(p.relative_to(root)):sha(p)for p in [patch_path,player_path]},
    'scripts_sha256':{str(p.relative_to(root)):sha(p)for p in scripts},'Library_game_screen':library,
    'limits':['game rendering remains CPU pixman','audio disabled','ScarletUI widget chrome and title updates not implemented',
        'VirGL in QEMU only; physical GPU throughput unverified','Player process restart verified; OS reboot persistence unverified'],
    'no_push_no_PR':True,'system_configuration_changes':False}
(root/'evidence/native-ui-progress.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps({'result':'PASS','Player_sha256':sha(binary),'proofs':reports,
    'Library_game_screen':library['library_file_id']},indent=2))
