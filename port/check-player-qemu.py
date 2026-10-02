#!/usr/bin/env python3
"""Start one isolated VM, capture Player, inject keys, and require clean exit."""
import argparse,hashlib,json,os,pathlib,signal,socket,subprocess,tempfile,time
root=pathlib.Path(__file__).resolve().parent.parent
p=argparse.ArgumentParser();p.add_argument('--staging',required=True);p.add_argument('--output',default=str(root/'evidence/qemu-player'))
p.add_argument('--limine-cache',default='/Users/petitstrawberry/Development/Rust/Scarlet/projects/aarch64-limine-full/.scarlet/images/.cache');a=p.parse_args()
out=pathlib.Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True)
(out/'display-result.json').write_text('{"result":"PENDING"}\n');(out/'serial.log').unlink(missing_ok=True)
with tempfile.TemporaryDirectory(prefix='native-player-',dir='/tmp') as temporary:
    qmp_path=pathlib.Path(temporary)/'qmp.sock'
    command=['python3',str(root/'Scarlet/tools/loader-smoke/run-qemu.py'),'--arch','aarch64','--accel','hvf',
       '--kernel',str(root/'evidence/guest-sws-kernel'),'--staging',a.staging,'--output',str(out),
       '--limine-cache',a.limine_cache,'--timeout','75','--input-devices','--qmp',str(qmp_path),
       '--cmdline','console=ttyS0 init=/init init.console=/dev/tty0 init.exec=/bin/player-test-init']
    log=(out/'harness.log').open('wb');child=subprocess.Popen(command,cwd=root,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    connection=None
    try:
        deadline=time.monotonic()+50
        def serial(): return (out/'serial.log').read_text(errors='replace') if (out/'serial.log').exists() else ''
        while 'PLAYER_NATIVE_LAUNCHED' not in serial() or not qmp_path.exists():
            if child.poll() is not None or 'SCARLET_LOADER_SMOKE_FAIL' in serial() or time.monotonic()>deadline:
                raise RuntimeError('Player did not launch; inspect serial.log')
            time.sleep(.1)
        connection=socket.socket(socket.AF_UNIX);connection.settimeout(5);connection.connect(str(qmp_path));stream=connection.makefile('rwb',buffering=0)
        assert 'QMP' in json.loads(stream.readline());checks=[]
        def execute(name,arguments=None):
            request={'execute':name}
            if arguments is not None:request['arguments']=arguments
            stream.write((json.dumps(request)+'\n').encode())
            while True:
                reply=json.loads(stream.readline())
                if 'error' in reply:raise RuntimeError(reply)
                if 'return' in reply:
                    checks.append({'request':request,'response':reply});(out/'qmp-checks.json').write_text(json.dumps(checks,indent=2)+'\n');return reply['return']
        def capture(name):
            file=out/(name+'.ppm');execute('screendump',{'filename':str(file)})
            data=file.read_bytes();head=data.split(b'\n',3);assert head[0]==b'P6' and head[2]==b'255'
            width,height=map(int,head[1].split());assert len(head[3])==width*height*3
            subprocess.run(['/usr/bin/sips','-s','format','png',str(file),'--out',str(out/(name+'.png'))],stdout=subprocess.DEVNULL,check=True)
            return (width,height),head[3]
        def key(code):
            for down in [True,False]:
                execute('input-send-event',{'events':[{'type':'key','data':{'key':{'type':'qcode','data':code},'down':down}}]});time.sleep(.15)
        execute('qmp_capabilities');time.sleep(6)
        screen,before=capture('native-player-browser')
        if 'SCARLET_LOADER_SMOKE_FAIL' in serial():raise RuntimeError('Player failed at startup')
        # Move to About. Comparing the pixels verifies the real input path.
        key('right');key('right');time.sleep(.5)
        _,after=capture('native-player-about')
        changed=sum(before[i:i+3]!=after[i:i+3] for i in range(0,len(before),3))
        if changed<1000:raise RuntimeError(f'No substantial UI change after keys ({changed} pixels)')
        # The guest exits on Escape-down. The smoke harness then closes QMP;
        # sending a key-up after that would race a successful VM termination.
        execute('input-send-event',{'events':[{'type':'key','data':{'key':{'type':'qcode','data':'esc'},'down':True}}]})
        child.wait(timeout=15)
        result=json.loads((out/'result.json').read_text());text=serial()
        assert child.returncode==0 and result['result']=='PASS'
        assert 'PLAYER_NATIVE_CLI_OK code=0' in text and 'PLAYER_NATIVE_GUEST_EXIT_OK code=0' in text
        report={'Player_sha256':hashlib.sha256((pathlib.Path(a.staging)/'bin/easyrpg-player').read_bytes()).hexdigest(),'result':'PASS','screen':screen,'input_changed_pixels':changed,'renderer':'software','SWS_BACKEND':'cpu',
          'Player_version':'0.8.1','native_driver':'scarlet','CLI':'--version exit 0','GUI_exit':'Escape exit 0',
          'qemu':result,'captures':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in out.glob('native-player-*.png')},
          'scope':'Player startup/browser/input/exit; no RPG game assets or gameplay tested'}
        (out/'display-result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
    except Exception as error:
        (out/'display-result.json').write_text(json.dumps({'result':'FAIL','error':str(error)},indent=2)+'\n');raise
    finally:
        if connection is not None:connection.close()
        if child.poll() is None:
            os.killpg(child.pid,signal.SIGTERM)
            try:child.wait(timeout=5)
            except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
        log.close()
