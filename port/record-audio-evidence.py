#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Bind audio/UI regression results to exact native binaries and source inputs."""
import hashlib,json,pathlib
root=pathlib.Path(__file__).resolve().parent.parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
native_path=root/'evidence/native-player-ui/result.json'
native=json.loads(native_path.read_text())
binary=root/'evidence/native-player-ui/easyrpg-player'
probe=root/'evidence/native-audio/scarlet-audio-probe'
assert native['binary_sha256']==sha(binary)
for path in [root/'evidence/native-player-ui/elf-audit.json',root/'evidence/native-audio/probe-elf-audit.json']:
    elf=json.loads(path.read_text())[0]
    assert elf['osabi']==83 and elf['elf_type']=='EXEC'
    assert not any(elf[k]for k in ['interpreter','needed','tls','undefined_relocated_symbols'])
proofs={}
for name in ['qemu-yume-ui-audio-final','qemu-yume-ui-audio-cpu-final']:
    directory=root/'evidence'/name
    report=json.loads((directory/'display-result.json').read_text())
    assert report['result']=='PASS' and report['Player_sha256']==sha(binary)
    assert report['audio']['result']=='PASS' and report['rounded_silhouette_and_continuous_border_verified']
    assert report['fullscreen_toggle_verified'] and report['titlebar_maximize_restore_verified']
    for capture in report['captures']:assert sha(directory/capture['file'])==capture['sha256']
    assert sha(directory/report['audio']['file'])==report['audio']['sha256']
    guest={}
    with (directory/'initramfs.cpio').open('rb')as archive:
        while True:
            header=archive.read(110);assert header[:6]==b'070701'
            fields=[int(header[6+8*i:14+8*i],16)for i in range(13)]
            size,name_size=fields[6],fields[11]
            entry=archive.read(name_size).rstrip(b'\0').decode()
            archive.seek((-(110+name_size))%4,1)
            if entry in ['init','bin/scarlet-ld','bin/sws','bin/sas','bin/easyrpg-player',
                'bin/scarlet-audio-probe','bin/yume-test-init','bin/fixture-tool',
                'share/fonts/Mplus1-Regular.ttf','share/fonts/MPLUS_FONTS_OFL.txt']:
                guest[entry]=hashlib.sha256(archive.read(size)).hexdigest()
            else:archive.seek(size,1)
            archive.seek((-size)%4,1)
            if entry=='TRAILER!!!':break
    assert guest['bin/easyrpg-player']==sha(binary) and guest['bin/scarlet-audio-probe']==sha(probe)
    assert 'AUDIO_C_ATEXIT_OK LIFO' in (directory/'serial.log').read_text()
    proofs[name]={'report':str((directory/'display-result.json').relative_to(root)),
        'report_sha256':sha(directory/'display-result.json'),'serial_sha256':sha(directory/'serial.log'),
        'qemu':report['qemu'],'renderer':report['renderer'],'audio':report['audio'],
        'save_summaries':report['save_summaries'],'guest_inputs_sha256':guest,
        'fullscreen_toggle_verified':report['fullscreen_toggle_verified'],
        'titlebar_close_verified':report['titlebar_close_verified'],
        'rounded_silhouette_and_continuous_border_verified':True}
gpu=proofs['qemu-yume-ui-audio-final']
assert gpu['titlebar_close_verified'] and len(gpu['save_summaries'])==2
assert all([s['map'],s['x'],s['y'],s['actors']]==[3,12,6,1]for s in gpu['save_summaries'])
native['guest_execution']='PASS';native['guest_result']=gpu['report']
native['cpu_fallback_result']=proofs['qemu-yume-ui-audio-cpu-final']['report']
native['audio_result']='evidence/qemu-yume-ui-audio-final/audio-result.json'
native_path.write_text(json.dumps(native,indent=2)+'\n')
probe_path=root/'evidence/native-audio/probe-build.json'
data=json.loads(probe_path.read_text());data['guest_execution']='PASS'
data['guest_results']=[p['report']for p in proofs.values()]
probe_path.write_text(json.dumps(data,indent=2)+'\n')
scripts=['scarlet-ui/bridge.rs','scarlet-ui/audio.rs','native-audio-probe.cpp','native-cxxabi.c',
    'build-player-ui.sh','build-audio-deps.sh','mark-player-ui.py','mark-audio-probe.py',
    'reproduce-yume-ui.sh','guest-yume-ui-init.rs','run-qemu-nfc.py','check-yume-ui-qemu.py',
    'audio-evidence.py','record-audio-evidence.py','AUDIO-NATIVE.md']
summary={'result':'PASS','Player_sha256':sha(binary),'audio_probe_sha256':sha(probe),
    'native_elf':native['elf'],'native_inputs_sha256':native['native_inputs_sha256'],
    'kernel_sha256':sha(root/'evidence/guest-sws-kernel'),
    'source_sha256':{f'port/{n}':sha(root/'port'/n)for n in scripts},
    'proofs':proofs,'original_software_Player_sha256':sha(root/'evidence/native-player/easyrpg-player'),
    'audio_formats':['WAV/dr_wav','MP3/mpg123 generic','MIDI/FM synthesis','WAV SE'],
    'audio_output':'Existing native SAS → /dev/audio0 → virtio-sound; 48 kHz S16LE stereo',
    'limits':['FM MIDI timbre differs from Windows GM sound bank','OGG/Opus/MOD not enabled',
        'Physical speakers, real hardware latency, and audio fidelity not measured',
        'Game rendering remains CPU pixman; SGFX performs scaling/presentation',
        'OS reboot save persistence and clean-machine native cache reconstruction unverified'],
    'failed_capture_analysis':['qemu-yume-ui-audio-1','qemu-yume-ui-audio-cpu-1'],
    'public_push':False,'system_configuration_changes':False}
assert summary['original_software_Player_sha256']=='116d4a2b6427a8b61a3549e7520c288fd1540034a3034fb6b3aa5a126bee85b5'
(root/'evidence/native-audio-progress.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps({'result':'PASS','Player_sha256':sha(binary),
    'runs':{name:data['qemu']for name,data in proofs.items()}},indent=2))
