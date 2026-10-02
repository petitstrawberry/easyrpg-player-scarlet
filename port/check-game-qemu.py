#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise real Player save/restart/load with original native liblcf fixture."""
import argparse,datetime,hashlib,json,os,pathlib,re,signal,socket,subprocess,tempfile,time
root=pathlib.Path(__file__).resolve().parent.parent
p=argparse.ArgumentParser();p.add_argument('--staging',required=True);p.add_argument('--output',required=True);p.add_argument('--limine-cache',required=True);a=p.parse_args()
out=pathlib.Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True)
if (out/'display-result.json').exists():raise SystemExit('Use a fresh evidence output directory; preserve earlier outcomes')
(out/'display-result.json').write_text('{"result":"PENDING"}\n')
with tempfile.TemporaryDirectory(prefix='native-game-',dir='/tmp') as temporary:
    qmp_path=pathlib.Path(temporary)/'qmp.sock'
    command=['python3',str(root/'Scarlet/tools/loader-smoke/run-qemu.py'),'--arch','aarch64','--accel','hvf',
      '--kernel',str(root/'evidence/guest-sws-kernel'),'--staging',a.staging,'--output',str(out),
      '--limine-cache',a.limine_cache,'--timeout','220','--input-devices','--qmp',str(qmp_path),
      '--cmdline','console=ttyS0 init=/init init.console=/dev/tty0 init.exec=/bin/game-test-init']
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
        wait_marker('GAME_PLAYER_LAUNCHED session=1')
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
            info['hero_pixels']=len(points)
            def pixel(x,y):return tuple(head[3][((32+y*2)*w+32+x*2)*3:((32+y*2)*w+32+x*2)*3+3])
            rows=[i for i in range(5) if pixel(72,16+16*i)==(64,112,168)]
            info['menu_index']=rows[0] if len(rows)==1 else None
            files=[i for i in range(3) if pixel(50,56+64*i)==(64,112,168)]
            info['file_index']=files[0] if len(files)==1 and info['menu_index'] is None else None
            if hero:
                if len(points)<100:raise RuntimeError(f'Original hero missing in {name}: {len(points)} pixels')
                info['hero_pixels']=len(points);info['hero_centroid']=[sum(x for x,y in points)/len(points),sum(y for x,y in points)/len(points)]
            captures.append(info);(out/'captures.json').write_text(json.dumps(captures,indent=2)+'\n');return info
        def save(slot):
            for attempt in range(4):
                key('esc',.2);time.sleep(1)
                state=capture(f'menu-open-{slot}-{attempt}')
                if state['menu_index'] is not None:break
            else:raise RuntimeError('Menu failed to open after key injection')
            for attempt in range(8):
                if state['menu_index']==3:break
                key('down' if state['menu_index']<3 else 'up')
                state=capture(f'menu-select-{slot}-{attempt}')
                assert state['menu_index'] is not None
            assert state['menu_index']==3
            capture(f'save-menu-{slot}')
            for attempt in range(4):
                key('ret',.2);time.sleep(1)
                state=capture(f'file-open-{slot}-{attempt}')
                if state['file_index'] is not None:break
            else:raise RuntimeError('Save file menu failed to open')
            for attempt in range(6):
                if state['file_index']==slot-1:break
                key('down' if state['file_index']<slot-1 else 'up')
                state=capture(f'file-select-{slot}-{attempt}')
                assert state['file_index'] is not None
            assert state['file_index']==slot-1
            capture(f'save-slots-{slot}')
            marker=f'Debug: Saving to Save{slot:02}.lsd'
            for attempt in range(4):
                key('ret',.2);time.sleep(1)
                if marker in serial():break
            wait_marker(marker,5)
            for attempt in range(4):
                key('esc',.2);time.sleep(1)
                if capture(f'map-return-{slot}-{attempt}')['hero_pixels']>=100:break
            else:raise RuntimeError('Map did not return after save')
        def close_player():
            keyevent('alt',True);keyevent('f4',True);time.sleep(.08);keyevent('f4',False);keyevent('alt',False)
        execute('qmp_capabilities');time.sleep(4)
        capture('title-first');key('ret');time.sleep(2)
        initial=capture('map-new-game',True)
        def move_to(world_x,name):
            target=initial['hero_centroid'][0]+(world_x-5)*32
            for attempt in range(8):
                state=capture(f'{name}-attempt-{attempt}',True)
                position=state['hero_centroid'][0]
                if abs(position-target)<1:return state
                key('right' if position<target else 'left',.06)
            raise RuntimeError(f'Movement did not reach world x={world_x}')
        move_to(7,'move-before-save');capture('map-before-save',True)
        save(1);capture('map-after-save',True);close_player()
        wait_marker('GAME_PLAYER_LAUNCHED session=2');time.sleep(4)
        capture('title-restarted');key('z');time.sleep(3) # allow the file menu transition to finish
        capture('load-slots')
        for attempt in range(4):
            key('ret',.2);time.sleep(2)
            if 'Debug: Loading Save Save01.lsd' in serial():break
        wait_marker('Debug: Loading Save Save01.lsd',5);time.sleep(3)
        capture('map-loaded',True);move_to(8,'move-after-load');capture('map-loaded-moved',True)
        save(2);capture('map-after-second-save',True);close_player()
        child.wait(timeout=20)
        result=json.loads((out/'result.json').read_text());text=serial()
        assert child.returncode==0 and result['result']=='PASS'and 'GAME_SAVE_RESTART_LOAD_OK'in text
        assert text.count('FIXTURE_SAVE_VALIDATED')==2 and 'GAME_PLAYER_EXIT_OK session=2 code=0'in text
        saves={}
        for match in re.finditer(r'FIXTURE_SAVE_HEX slot=(\d+) ([0-9a-f]+)',text):
            slot=int(match[1]);data=bytes.fromhex(match[2]);f=out/f'Save{slot:02}.lsd';f.write_bytes(data)
            saves[f.name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
        assert len(saves)==2
        report={'result':'PASS','Player_version':'0.8.1','native_driver':'scarlet','renderer':'software','SWS_BACKEND':'cpu',
          'fixture_license':'MIT, original generator/game data/geometric PNG assets','Player_sha256':hashlib.sha256((pathlib.Path(a.staging)/'bin/easyrpg-player').read_bytes()).hexdigest(),
          'sequence':['title','new game map(5,5)','move to(7,5)','Save01 via real menu','Player exit 0','new Player process','Continue via real title menu','load Save01','move to(8,5)','Save02 via real menu','Player exit 0'],
          'validation':'native liblcf parses real Player saves; Save01 map=1 x=7 y=5 party=[1], Save02 map=1 x=8 y=5 party=[1]',
          'restart_scope':'Player process restart in the same isolated VM, not OS power-cycle','saves':saves,'captures':captures,'qemu':result,
          'limitations':['synthetic single map and actor only','no events/battle/audio/Japanese encoding','no GPU performance claims']}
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
