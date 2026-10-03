#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Record runtime mode tests bound to the same native Player/probe binaries."""
import argparse,hashlib,json,pathlib
root=pathlib.Path(__file__).resolve().parent.parent
p=argparse.ArgumentParser()
for mode in ['sgfx','sdl2','cpu','sdl2-off']:
    p.add_argument('--'+mode,default=str(root/'evidence'/('qemu-yume-unified-'+mode)))
a=p.parse_args();sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
native_path=root/'evidence/native-player-unified/result.json'
native=json.loads(native_path.read_text());binary=root/'evidence/native-player-unified/easyrpg-player'
assert native['binaries']['easyrpg-player']['sha256']==sha(binary)
runs={}
for mode,path in vars(a).items():
    mode=mode.replace('_','-');directory=pathlib.Path(path)
    report=json.loads((directory/'display-result.json').read_text())
    log=(directory/'serial.log').read_text(errors='replace')
    assert report['result']=='PASS' and report['Player_sha256']==sha(binary)
    assert report['qemu']['result']=='PASS' and report['qemu']['qemu_exit_code']==0
    assert 'YUME_ENV_INVALID_OK variable=EASYRPG_UI code=2' in log
    assert 'YUME_ENV_INVALID_OK variable=EASYRPG_AUDIO code=2' in log
    ui='sdl2'if mode.startswith('sdl2')else'scarletui'
    assert f'SCARLET_UI_SELECT backend={ui}' in log
    assert f'SCARLET_UI_SELECT backend={"scarletui"if ui=="sdl2"else"sdl2"}'not in log
    if mode=='sdl2-off':
        assert 'SCARLET_AUDIO_'not in log and report['audio']is None
    else:
        assert report['audio']['result']=='PASS'
        assert sha(directory/report['audio']['file'])==report['audio']['sha256']
        if mode in ['sgfx','sdl2']:
            assert len(report['save_summaries'])==2
            assert all([s['map'],s['x'],s['y'],s['actors']]==[3,12,6,1]for s in report['save_summaries'])
        if ui=='scarletui':
            assert report['rounded_silhouette_and_continuous_border_verified']
            assert report['fullscreen_toggle_verified']and report['titlebar_maximize_restore_verified']
    for capture in report['captures']:assert sha(directory/capture['file'])==capture['sha256']
    runs[mode]={'result':'PASS','UI':ui,'audio_mode':'off'if mode=='sdl2-off'else'sas',
        'report':str(directory/'display-result.json'),'report_sha256':sha(directory/'display-result.json'),
        'serial_sha256':sha(directory/'serial.log'),'qemu':report['qemu'],
        'save_summaries':report['save_summaries'],'audio':report['audio']}
native['guest_execution']='PASS';native['runtime_mode_results']=runs
native_path.write_text(json.dumps(native,ensure_ascii=False,indent=2)+'\n')
summary={'result':'PASS','Player_sha256':sha(binary),'Player_source_revision':native['source_revision'],
    'audio_probe_sha256':native['binaries']['scarlet-audio-probe']['sha256'],
    'same_binary_all_modes':True,'runtime_modes':{'EASYRPG_UI':['scarletui','sdl2'],
        'EASYRPG_AUDIO':['sas','off'],'SCARLET_UI_BACKEND':['sgfx','cpu']},
    'invalid_environment_rejected':True,'runs':runs,
    'native_elf':native['binaries']['easyrpg-player']['elf'],
    'native_inputs_sha256':native['native_inputs_sha256'],
    'limits':['Physical audio fidelity/latency and real GPU performance unverified',
        'MIDI uses FM synthesis; OGG/Opus/MOD disabled',
        'OS reboot save persistence and clean native toolchain/cache reconstruction unverified']}
(root/'evidence/native-unified-progress.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'result':'PASS','Player_sha256':sha(binary),
    'runs':{name:value['qemu']for name,value in runs.items()}},indent=2))
