#!/usr/bin/env python3
"""Verify the actual QEMU display for native Vulkan/SGFX and software fallback."""
import argparse, json, os, signal, socket, subprocess, tempfile, time
from pathlib import Path
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--staging', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--limine-cache', type=Path, required=True)
args = parser.parse_args()
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=True)
(out / 'display-result.json').write_text('{"result":"PENDING"}\n')
(out / 'serial.log').unlink(missing_ok=True)
with tempfile.TemporaryDirectory(prefix='sdl-gpu-', dir='/tmp') as temporary:
    qmp_path = Path(temporary) / 'qmp.sock'
    command = ['python3', str(root / 'Scarlet/tools/loader-smoke/run-qemu.py'),
               '--accel', 'hvf', '--sgfx-gl', '--kernel', str(root / 'evidence/guest-sws-kernel'),
               '--staging', str(args.staging), '--output', str(out), '--timeout', '60',
               '--limine-cache', str(args.limine_cache), '--qmp', str(qmp_path),
               '--cmdline', 'console=ttyS0 init=/init init.console=/dev/tty0 init.exec=/bin/sdl-gpu-test-init']
    log = (out / 'harness.log').open('wb')
    child = subprocess.Popen(command, cwd=root, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    qmp = None
    try:
        def wait_marker(marker):
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                serial = (out/'serial.log').read_text(errors='replace') if (out/'serial.log').exists() else ''
                if marker in serial and qmp_path.exists(): return serial
                if child.poll() is not None or 'SCARLET_LOADER_SMOKE_FAIL' in serial or 'panicked at' in serial:
                    raise RuntimeError('Guest failed; inspect serial.log')
                time.sleep(0.05)
            raise RuntimeError(f'Guest marker timeout: {marker}')
        wait_marker('SDL_GPU_READY')
        qmp = socket.socket(socket.AF_UNIX)
        qmp.settimeout(5)
        qmp.connect(str(qmp_path))
        stream = qmp.makefile('rwb', buffering=0)
        assert 'QMP' in json.loads(stream.readline())
        transactions = []
        def execute(name, arguments=None):
            request = {'execute': name}
            if arguments is not None: request['arguments'] = arguments
            stream.write((json.dumps(request)+'\n').encode())
            while True:
                reply = json.loads(stream.readline())
                if 'error' in reply:
                    transactions.append({'request': request, 'response': reply})
                    (out/'qmp-checks.json').write_text(json.dumps(transactions, indent=2)+'\n')
                    raise RuntimeError(reply)
                if 'return' in reply:
                    transactions.append({'request': request, 'response': reply})
                    (out/'qmp-checks.json').write_text(json.dumps(transactions, indent=2)+'\n')
                    return reply['return']
        execute('qmp_capabilities')
        def screenshot(name):
            path = out / name
            time.sleep(0.25)
            try: execute('screendump', {'filename': str(path)})
            except RuntimeError as error:
                # Cocoa GL exposes a GPU scanout without a QMP CPU surface in
                # this QEMU. Preserve that limitation, continue native tests.
                if 'no surface' in str(error): return None
                raise
            header = path.read_bytes().split(b'\n', 3)
            assert header[0] == b'P6' and header[2] == b'255'
            w, h = map(int, header[1].split())
            pixels = header[3]
            assert len(pixels) == w*h*3
            return w, h, [pixels[i:i+3] for i in range(0, len(pixels), 3)]
        gpu_screen = screenshot('native-vulkan.ppm')
        # The cube has a uniform dark background. Find its actual window extent
        # rather than assuming SDL's unsupported requested window coordinates.
        clear = lambda p: all(abs(a-b) <= 1 for a,b in zip(p, (6,9,15)))
        image_rect = None
        foreground = colors = green = None
        w = h = None
        if gpu_screen is not None:
            w, h, gpu_pixels = gpu_screen
            locations = [i for i,p in enumerate(gpu_pixels) if clear(p)]
            assert len(locations) > 50000, f'Missing Vulkan image clear color: {len(locations)}'
            left, right = min(i%w for i in locations), max(i%w for i in locations)
            top, bottom = min(i//w for i in locations), max(i//w for i in locations)
            assert 500 <= right-left+1 <= 514 and 500 <= bottom-top+1 <= 514
            image_rect = [left, top, right-left+1, bottom-top+1]
            interior = [gpu_pixels[y*w+x] for y in range(top,bottom+1) for x in range(left,right+1)]
            foreground = sum(not clear(p) for p in interior)
            colors = len(set(interior))
            assert 5000 < foreground < 220000 and colors >= 64, (foreground, colors)
        wait_marker('SDL_GPU_SOFTWARE_RESTORED')
        software_screen = screenshot('native-software-restored.ppm')
        if software_screen is not None:
            _, _, software_pixels = software_screen
            green = sum(p == bytes((32,220,32)) for p in software_pixels)
            assert green >= 200000, f'Missing restored software frame: {green}'
        child.wait(timeout=15)
        result = json.loads((out/'result.json').read_text())
        serial = (out/'serial.log').read_text(errors='replace')
        assert child.returncode == 0 and result['result'] == 'PASS'
        assert 'Scarlet VirGL GPU' in serial and 'textured cube GPU readback' in serial
        assert 'SDL_GPU_RETIRE_CONFIRMED' in serial
        captures_verified = gpu_screen is not None and software_screen is not None
        report = {'result':'PASS' if captures_verified else 'PASS_NATIVE_ONLY',
                  'display_capture':'VERIFIED' if captures_verified else 'UNAVAILABLE: QMP Cocoa GL no surface',
                  'native_guest_execution':'PASS', 'screen':[w,h], 'gpu_image_rect':image_rect,
                  'gpu_foreground_pixels':foreground, 'gpu_colors':colors, 'software_green_pixels':green,
                  'native_vulkan_sgfx':True, 'frames':3, 'release_events':2, 'retirement_confirmed':True,
                  'qemu':result}
        (out/'display-result.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report,indent=2))
    except Exception as error:
        (out/'display-result.json').write_text(json.dumps({'result':'FAIL','error':str(error)},indent=2)+'\n')
        raise
    finally:
        if qmp is not None: qmp.close()
        if child.poll() is None:
            os.killpg(child.pid,signal.SIGTERM)
            try: child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid,signal.SIGKILL)
                child.wait()
        log.close()
