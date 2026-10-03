#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise official Yume Nikki 0.10 through native Scarlet Player."""
import argparse,datetime,hashlib,importlib.util,json,os,pathlib,re,signal,socket,subprocess,tempfile,time
root=pathlib.Path(__file__).resolve().parent.parent
p=argparse.ArgumentParser();p.add_argument('--staging',required=True);p.add_argument('--output',required=True);p.add_argument('--limine-cache',required=True);p.add_argument('--save-restart',action='store_true');p.add_argument('--audio',action='store_true');a=p.parse_args()
out=pathlib.Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True)
if (out/'display-result.json').exists():raise SystemExit('Use a fresh evidence output directory; preserve earlier outcomes')
(out/'display-result.json').write_text('{"result":"PENDING"}\n')
with tempfile.TemporaryDirectory(prefix='native-game-',dir='/tmp') as temporary:
    qmp_path=pathlib.Path(temporary)/'qmp.sock'
    command=['python3',str(root/'port/run-qemu-nfc.py'),'--arch','aarch64','--accel','hvf',
      '--kernel',str(root/'evidence/guest-sws-kernel'),'--staging',a.staging,'--output',str(out),
      '--limine-cache',a.limine_cache,'--timeout','240'if a.audio else'190','--input-devices','--qmp',str(qmp_path),
      '--cmdline','console=ttyS0 init=/init init.console=/dev/tty0 init.exec=/bin/yume-test-init']
    log=(out/'harness.log').open('wb');child=subprocess.Popen(command,cwd=root,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    connection=None;checks=[];captures=[]
    def serial():return (out/'serial.log').read_text(errors='replace') if (out/'serial.log').exists()else ''
    def wait_marker(marker,timeout=35):
        deadline=time.monotonic()+timeout
        while marker not in serial():
            if child.poll()is not None or 'SCARLET_LOADER_SMOKE_FAIL' in serial() or time.monotonic()>deadline:
                raise RuntimeError(f'Missing {marker}; inspect serial.log')
            time.sleep(.1)
    try:
        wait_marker('YUME_PLAYER_LAUNCHED',70 if a.audio else 35)
        connection=socket.socket(socket.AF_UNIX);connection.settimeout(5);connection.connect(str(qmp_path));stream=connection.makefile('rwb',buffering=0)
        assert 'QMP'in json.loads(stream.readline())
        def execute(name,arguments=None):
            request={'execute':name}
            if arguments is not None:request['arguments']=arguments
            stream.write((json.dumps(request)+'\n').encode())
            while True:
                line=stream.readline()
                if not line:raise RuntimeError('QMP closed')
                reply=json.loads(line)
                if 'error'in reply:raise RuntimeError(reply)
                if 'return'in reply:
                    checks.append({'request':request,'response':reply});(out/'qmp-checks.json').write_text(json.dumps(checks,indent=2)+'\n');return reply['return']
        def keyevent(code,down):execute('input-send-event',{'events':[{'type':'key','data':{'key':{'type':'qcode','data':code},'down':down}}]})
        def key(code,hold=.08):keyevent(code,True);time.sleep(hold);keyevent(code,False);time.sleep(.8)
        def capture(name,hero=False):
            path=out/(name+'.ppm');execute('screendump',{'filename':str(path)})
            data=path.read_bytes();head=data.split(b'\n',3);assert head[0]==b'P6'and head[2]==b'255'
            w,h=map(int,head[1].split());assert len(head[3])==w*h*3
            png=out/(name+'.png');subprocess.run(['/usr/bin/sips','-s','format','png',str(path),'--out',str(png)],stdout=subprocess.DEVNULL,check=True)
            info={'file':png.name,'sha256':hashlib.sha256(png.read_bytes()).hexdigest(),'captured_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'screen':[w,h]}
            points=[(i//3%w,i//3//w)for i in range(0,len(head[3]),3)if head[3][i:i+3]==b'\xff\xe6\x50']
            if hero:
                if len(points)<100:raise RuntimeError(f'Original hero missing in {name}: {len(points)} pixels')
                info['hero_pixels']=len(points);info['hero_centroid']=[sum(x for x,y in points)/len(points),sum(y for x,y in points)/len(points)]
            hair=[(i//3%w,i//3//w) for i in range(0,len(head[3]),3) if head[3][i:i+3]==bytes((86,62,65))]
            if hair:info['hair_bounds']=[min(x for x,y in hair),min(y for x,y in hair),max(x for x,y in hair),max(y for x,y in hair)]
            captures.append(info);(out/'captures.json').write_text(json.dumps(captures,indent=2)+'\n');return info
        def close_player():
            keyevent('alt',True);keyevent('f4',True);time.sleep(.08);keyevent('f4',False);keyevent('alt',False)
        execute('qmp_capabilities');time.sleep(7)
        capture('yume-title');key('ret');time.sleep(12)
        capture('yume-introduction')
        for page in range(8):
            key('ret');time.sleep(1);capture(f'yume-intro-step-{page+1}')
        time.sleep(3);room_start=capture('yume-new-game');key('right');capture('yume-move-right')
        key('esc');time.sleep(1);capture('yume-menu');key('esc');time.sleep(1)
        capture('yume-map-after-menu')
        if a.save_restart:
            # Inspect the actual character image after each movement; QMP taps may be missed.
            initial=room_start['hair_bounds'];origin=[(initial[0]+initial[2])/2,(initial[1]+initial[3])/2]
            for attempt in range(12):
                state=capture(f'yume-desk-navigation-{attempt}')
                bounds=state['hair_bounds'];position=[(bounds[0]+bounds[2])/2,(bounds[1]+bounds[3])/2]
                target=[origin[0]+64,origin[1]-64] # (10,9) -> (12,7)
                dx=target[0]-position[0];dy=target[1]-position[1]
                if abs(dx)<6 and abs(dy)<6:break
                key(('right' if dx>0 else 'left') if abs(dx)>=6 else ('down' if dy>0 else 'up'),.06)
            else:raise RuntimeError('Did not reach the desk approach')
            capture('yume-desk')
            for attempt in range(6):
                key('ret',.2);time.sleep(3);capture(f'yume-desk-interaction-{attempt}')
                if 'Debug: Saving to Save01.lsd' in serial():break
            else:raise RuntimeError('The desk interaction did not create Save01')
            capture('yume-after-save')
        close_player()
        if a.save_restart:
            wait_marker('YUME_PLAYER_LAUNCHED session=2');time.sleep(7)
            capture('yume-title-restarted');key('ret');time.sleep(4)
            capture('yume-load-slots')
            for attempt in range(4):
                key('ret',.2);time.sleep(3)
                if 'Debug: Loading Save Save01.lsd' in serial():break
            wait_marker('Debug: Loading Save Save01.lsd',5);time.sleep(5)
            capture('yume-loaded-room');key('left');time.sleep(1);capture('yume-loaded-movement')
            close_player()
            wait_marker('YUME_SAVE_RESTART_LOAD_OK')
        child.wait(timeout=20)
        result=json.loads((out/'result.json').read_text());text=serial()
        assert child.returncode==0 and result['result']=='PASS' and 'YUME_PLAYER_EXIT_OK session=1 code=0' in text
        assert 'NATIVE_CP932_ROUNDTRIP_OK' in text and '2k3=true' in text
        if a.save_restart:
            assert text.count('YUME_SAVE_VALIDATED')==2
            assert 'Debug: Loading Save Save01.lsd' in text and 'YUME_PLAYER_EXIT_OK session=2 code=0' in text
        save_summaries=[dict(zip(['map','x','y','actors','steps'],map(int,m))) for m in re.findall(r'YUME_SAVE_SUMMARY map=(\d+) x=(\d+) y=(\d+) actors=(\d+) steps=(\d+)',text)]
        if a.save_restart:
            assert len(save_summaries)==2 and all([v['map'],v['x'],v['y'],v['actors']]==[3,12,6,1] for v in save_summaries)
        audio_result=None
        if a.audio:
            spec=importlib.util.spec_from_file_location('audio_evidence',root/'port/audio-evidence.py')
            audio_check=importlib.util.module_from_spec(spec);spec.loader.exec_module(audio_check)
            audio_result=audio_check.check_audio(out)
        report={'save_summaries':save_summaries,'result':'PASS','game':'Yume Nikki official freeware 0.10','Player_version':'0.8.1',
          'Player_sha256':hashlib.sha256((pathlib.Path(a.staging)/'bin/easyrpg-player').read_bytes()).hexdigest(),
          'sequence':['title','New game','room movement','menu open/close']+(['desk Save01','Player exit 0','Player process restart','Continue','load Save01','loaded room','Player exit 0'] if a.save_restart else ['Player exit 0']),
          'captures':captures,'qemu':result,'renderer':'software','SWS_BACKEND':'cpu',
          'audio':audio_result,'save_restart_test':a.save_restart,'limitations':([]if a.audio else['audio disabled'])+['no GPU performance claim','Player process restart only; OS persistence not exercised']}
        (out/'display-result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
    except Exception as error:
        (out/'display-result.json').write_text(json.dumps({'result':'FAIL','error':str(error),'captures':captures},indent=2)+'\n');raise
    finally:
        if connection is not None:connection.close()
        if child.poll()is None:
            os.killpg(child.pid,signal.SIGTERM)
            try:child.wait(timeout=5)
            except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
        log.close()
