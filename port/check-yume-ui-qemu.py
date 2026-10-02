#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise official Yume Nikki 0.10 through native Scarlet Player."""
import argparse,datetime,hashlib,importlib.util,json,os,pathlib,re,signal,socket,subprocess,tempfile,time
root=pathlib.Path(__file__).resolve().parent.parent
p=argparse.ArgumentParser();p.add_argument('--staging',required=True);p.add_argument('--output',required=True);p.add_argument('--limine-cache',required=True);p.add_argument('--save-restart',action='store_true');p.add_argument('--cpu',action='store_true');p.add_argument('--audio',action='store_true');a=p.parse_args()
out=pathlib.Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True)
if (out/'display-result.json').exists():raise SystemExit('Use a fresh evidence output directory; preserve earlier outcomes')
(out/'display-result.json').write_text('{"result":"PENDING"}\n')
with tempfile.TemporaryDirectory(prefix='native-game-',dir='/tmp') as temporary:
    qmp_path=pathlib.Path(temporary)/'qmp.sock'
    command=['python3',str(root/'port/run-qemu-nfc.py'),'--arch','aarch64','--accel','hvf',
      '--kernel',str(root/'evidence/guest-sws-kernel'),'--staging',a.staging,'--output',str(out),
      '--limine-cache',a.limine_cache,'--timeout','300'if a.audio else'240','--input-devices','--qmp',str(qmp_path),
      '--cmdline','console=ttyS0 init=/init init.console=/dev/tty0 init.exec=/bin/yume-test-init']
    if not a.cpu:command.append('--sgfx-gl')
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
        wait_marker('SCARLET_UI_FRAME frames=1',45)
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
                if 'error'in reply:
                    checks.append({'request':request,'response':reply});(out/'qmp-checks.json').write_text(json.dumps(checks,indent=2)+'\n');raise RuntimeError(reply)
                if 'return'in reply:
                    checks.append({'request':request,'response':reply});(out/'qmp-checks.json').write_text(json.dumps(checks,indent=2)+'\n');return reply['return']
        def keyevent(code,down):execute('input-send-event',{'events':[{'type':'key','data':{'key':{'type':'qcode','data':code},'down':down}}]})
        def key(code,hold=.08):keyevent(code,True);time.sleep(hold);keyevent(code,False);time.sleep(.8)
        def capture(name,hero=False):
            if child.poll() is not None or 'SCARLET_LOADER_SMOKE_FAIL' in serial():
                raise RuntimeError('Guest exited or reported a failure before capture; inspect serial.log')
            path=out/(name+'.ppm');png=out/(name+'.png')
            if a.cpu:
                execute('screendump',{'filename':str(path)})
                data=path.read_bytes();head=data.split(b'\n',3);assert head[0]==b'P6'and head[2]==b'255'
                w,h=map(int,head[1].split());assert len(head[3])==w*h*3
                subprocess.run(['/usr/bin/sips','-s','format','png',str(path),'--out',str(png)],stdout=subprocess.DEVNULL,check=True)
                capture_source='QMP CPU surface'
            else:
                # Cocoa GL has no QMP CPU surface. Capture the dedicated QEMU
                # window on this Mac, using its exact process/socket identity.
                listing=subprocess.check_output(['/bin/ps','-axo','pid=,command='],text=True)
                matches=[int(line.strip().split(None,1)[0])for line in listing.splitlines()if 'qemu-system-aarch64' in line and str(qmp_path) in line]
                assert len(matches)==1,matches
                window_check=subprocess.run([str(root/'build-host-ui/qemu-window'),str(matches[0]),'--hide'],capture_output=True,text=True,check=True)
                windows=json.loads(window_check.stdout)
                if not windows:(out/'window-diagnostic.json').write_text(window_check.stderr+'\n')
                assert len(windows)==1,windows
                (out/'qemu-window.json').write_text(json.dumps(windows,indent=2)+'\n')
                window_id=windows[0]['kCGWindowNumber']
                subprocess.run(['/usr/sbin/screencapture','-x','-o','-l',str(window_id),str(png)],check=True,timeout=15)
                spec=importlib.util.spec_from_file_location('png_pixels',root/'port/png-pixels.py');pixels=importlib.util.module_from_spec(spec);spec.loader.exec_module(pixels)
                w,h,rgb=pixels.read_png(png);head=[b'P6',f'{w} {h}'.encode(),b'255',rgb]
                path.write_bytes(b'\n'.join(head[:3])+b'\n'+rgb)
                capture_source='Mac capture of isolated Cocoa GL QEMU window'
            info={'file':png.name,'sha256':hashlib.sha256(png.read_bytes()).hexdigest(),'captured_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'screen':[w,h],'capture_source':capture_source}
            if name.endswith('-window') or name.endswith('-maximized') or name.endswith('-restored-window'):
                ratio=w/1280;chrome=0 if a.cpu else h-w*800/1280
                sizes=re.findall(r'SCARLET_UI_VIEWPORT source=320x240 target=(\d+)x(\d+)',serial())
                assert sizes,'Native window extent missing'
                info['surface_size']=list(map(int,sizes[-1]))
                # The standard titlebar has a wide light-grey row. Observe
                # its actual guest position rather than assume WM placement.
                minimum=int((1200 if name.endswith('-maximized') else 580)*ratio)
                for y in range(int(chrome),h):
                    start=None
                    for x in range(w+1):
                        pixel=head[3][(y*w+x)*3:(y*w+x)*3+3] if x<w else b''
                        grey=len(pixel)==3 and min(pixel)>=140 and max(pixel)-min(pixel)<=3
                        if grey and start is None:start=x
                        elif not grey and start is not None:
                            if x-start>=minimum:
                                info['titlebar_position']=[start/ratio,(y-chrome)/ratio]
                                break
                            start=None
                    if 'titlebar_position' in info:break
                assert 'titlebar_position' in info,'Standard ScarletUI titlebar missing'
                x0,y0=info['titlebar_position'];y0=int(y0*ratio+chrome);x0=int(x0*ratio)
                mid=y0+int(16*ratio)
                # Rounded top edges shorten the first grey row. Locate the
                # straight left edge halfway down the standard titlebar.
                candidates=[x for x in range(max(0,x0-int(32*ratio)),x0+1)
                    if min(head[3][(mid*w+x)*3:(mid*w+x)*3+3])>=140]
                assert candidates
                x0=min(candidates);info['titlebar_position']=[x0/ratio,(y0-chrome)/ratio]
                width,height=info['surface_size'];right=x0+int(width*ratio)-1;bottom=y0+int(height*ratio)-1
                at=lambda x,y:tuple(head[3][(y*w+x)*3:(y*w+x)*3+3])
                desktop=at(max(0,x0-int(4*ratio)),max(int(chrome),y0-int(4*ratio)))
                corners=[at(x0,y0),at(right,y0),at(x0,bottom),at(right,bottom)]
                assert all(max(abs(c-d)for c,d in zip(color,desktop))<=3 for color in corners),(corners,desktop)
                assert min(at(x0+int(50*ratio),y0+int(5*ratio)))>=140
                info['rounded_corners_desktop_rgb']=desktop
                spec=importlib.util.spec_from_file_location('window_corners',root/'port/window-corners.py')
                corner_check=importlib.util.module_from_spec(spec);spec.loader.exec_module(corner_check)
                info['rounded_shape_and_border']=corner_check.check_corners(
                    head[3],w,(x0,y0),(width,height),ratio,desktop)
                glyphs=sum(1 for y in range(y0+int(5*ratio),y0+int(27*ratio))
                    for x in range(x0+int(12*ratio),x0+int(350*ratio))
                    if max(head[3][(y*w+x)*3:(y*w+x)*3+3])<100)
                assert glyphs>50*ratio*ratio,'Application title glyphs missing from actual window'
                info['title_glyph_pixels']=glyphs
            if name.startswith('yume-title') and 'window' not in name and 'restarted' not in name and 'maximized' not in name:
                # Verify the actual logo's extent/centering, not just a size log.
                chrome=0 if a.cpu else h-w*800/1280
                points=[(x,y)for y in range(int(chrome),int(chrome+w*800/1280*.42))for x in range(w)
                    if min(head[3][(y*w+x)*3:(y*w+x)*3+3])>=190]
                assert points,'Title logo missing from actual display'
                bounds=[min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points)]
                assert .28*w<bounds[2]-bounds[0]<.34*w,bounds
                assert abs((bounds[0]+bounds[2])/2-w/2)<.01*w,bounds
                info['fullscreen_logo_bounds']=bounds
            points=[(i//3%w,i//3//w)for i in range(0,len(head[3]),3)if head[3][i:i+3]==b'\xff\xe6\x50']
            if hero:
                if len(points)<100:raise RuntimeError(f'Original hero missing in {name}: {len(points)} pixels')
                info['hero_pixels']=len(points);info['hero_centroid']=[sum(x for x,y in points)/len(points),sum(y for x,y in points)/len(points)]
            hair=[(i//3%w,i//3//w) for i in range(0,len(head[3]),3) if head[3][i:i+3]==bytes((86,62,65))]
            if hair:info['hair_bounds']=[min(x for x,y in hair),min(y for x,y in hair),max(x for x,y in hair),max(y for x,y in hair)]
            captures.append(info);(out/'captures.json').write_text(json.dumps(captures,indent=2)+'\n');return info
        def close_player():
            keyevent('alt',True);keyevent('f4',True);time.sleep(.08);keyevent('f4',False);keyevent('alt',False)
        def click_titlebar(info,index,width):
            width=info['surface_size'][0]
            x,y=info['titlebar_position'];x+=width-17-34*index;y+=16
            execute('input-send-event',{'events':[
                {'type':'abs','data':{'axis':'x','value':int(x)*32767//1279}},
                {'type':'abs','data':{'axis':'y','value':int(y)*32767//799}}]})
            time.sleep(.3)
            execute('input-send-event',{'events':[{'type':'btn','data':{'button':'left','down':True}}]})
            time.sleep(.12)
            execute('input-send-event',{'events':[{'type':'btn','data':{'button':'left','down':False}}]})
            time.sleep(2)
        def park_pointer():
            execute('input-send-event',{'events':[
                {'type':'abs','data':{'axis':'x','value':0}},
                {'type':'abs','data':{'axis':'y','value':32767}}]})
            time.sleep(.3)
        execute('qmp_capabilities');time.sleep(7)
        capture('yume-title-fullscreen')
        assert 'SCARLET_UI_FULLSCREEN fullscreen=true' in serial()
        assert 'target=1280x800' in serial()
        key('f4',.2);time.sleep(2);window=capture('yume-title-window')
        assert re.search(r'SCARLET_UI_APP_TITLE_FONT app=EasyRPG Player measured=[1-9]\d*x[1-9]\d*',serial())
        assert 'title="ゆめにっき - EasyRPG Player"' in serial()
        assert 'SCARLET_UI_FULLSCREEN fullscreen=false' in serial()
        assert 'content_offset=1,32 decoration_size=2,33' in serial()
        assert 'corner_radius=10 transparent_surface=true' in serial()
        click_titlebar(window,1,642);wait_marker('SCARLET_UI_WINDOW_ACTION MaximizeRequested',5)
        maximized=capture('yume-title-maximized')
        click_titlebar(maximized,1,1280);wait_marker('SCARLET_UI_WINDOW_ACTION RestoreRequested',5)
        capture('yume-title-restored-window')
        key('f4',.2);time.sleep(2);park_pointer();capture('yume-title-fullscreen-restored')
        key('ret');time.sleep(12)
        capture('yume-introduction')
        for page in range(12):
            if 'Debug: Loaded Map Map0003.lmu' in serial():break
            key('ret');time.sleep(1);capture(f'yume-intro-step-{page+1}')
        wait_marker('Debug: Loaded Map Map0003.lmu',10)
        time.sleep(3);room_start=capture('yume-new-game');key('right');capture('yume-move-right')
        key('esc');time.sleep(1);capture('yume-menu');key('esc');time.sleep(1)
        capture('yume-map-after-menu')
        if a.save_restart:
            # Inspect the actual character image after each movement; QMP taps may be missed.
            initial=room_start['hair_bounds'];origin=[(initial[0]+initial[2])/2,(initial[1]+initial[3])/2]
            for attempt in range(12):
                state=capture(f'yume-desk-navigation-{attempt}')
                bounds=state['hair_bounds'];position=[(bounds[0]+bounds[2])/2,(bounds[1]+bounds[3])/2]
                # Fullscreen 4:3 fit: 320x240 -> 1066.667x800. Mac captures
                # may also have a Retina pixel ratio, derived from window width.
                tile=16*(800/240)*(state['screen'][0]/1280)
                target=[origin[0]+2*tile,origin[1]-2*tile] # (10,9) -> (12,7)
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
            key('f4',.2);time.sleep(2);closing=capture('yume-close-window')
            click_titlebar(closing,0,642);wait_marker('SCARLET_UI_WINDOW_ACTION CloseRequested',5)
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
          'captures':captures,'qemu':result,'renderer':'ScarletUI '+('CPU' if a.cpu else 'SGFX'),'SWS_BACKEND':'cpu' if a.cpu else 'sgfx',
          'fullscreen_toggle_verified':True,'fullscreen_viewport':[106.667,0,1066.667,800],'unscaled_source':[320,240],
          'source_bytes_per_frame':307200,'save_restart_test':a.save_restart,
          'standard_window_frame_verified':True,'titlebar_maximize_restore_verified':True,
          'titlebar_close_verified':a.save_restart,
          'application_title_verified':'ゆめにっき - EasyRPG Player',
          'rounded_transparent_corners_verified':True,
          'rounded_silhouette_and_continuous_border_verified':True,
          'audio':audio_result,
          'limitations':([]if a.audio else['audio disabled'])+['no physical GPU performance claim; virtual VirGL device','Player process restart only; OS persistence not exercised']}
        if not a.cpu:
            assert 'SCARLET_UI_OPEN renderer=Sgfx compositor=Sgfx' in text
            assert 'SCARLET_UI_PRESENT_FAILED' not in text and 'SCARLET_UI_OPEN_FAILED' not in text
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
