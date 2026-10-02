#!/usr/bin/env python3
"""Isolated real-SWS display/input check; never attaches to another VM."""
import argparse
import json
import os
from pathlib import Path
import socket
import signal
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path, default=root / "evidence/qemu-sdl-sws")
parser.add_argument("--staging", type=Path, default=root / "evidence/guest-root")
parser.add_argument("--kernel", type=Path, default=root / "evidence/guest-kernel")
parser.add_argument("--limine-cache", type=Path, default=Path("/Users/petitstrawberry/Development/Rust/Scarlet/projects/aarch64-limine-full/.scarlet/images/.cache"))
args = parser.parse_args()
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=True)
(out / "display-input-result.json").write_text('{"result":"PENDING"}\n')
# Prevent a rerun from reading the previous guest's READY marker before the
# new harness has reached its own initialization/serial-log reset.
(out / "serial.log").unlink(missing_ok=True)
(out / "result.json").write_text('{"result":"PREPARING"}\n')

with tempfile.TemporaryDirectory(prefix="sdl-sws-", dir="/tmp") as temporary:
    qmp_path = Path(temporary) / "qmp.sock"
    command = ["python3", str(root / "Scarlet/tools/loader-smoke/run-qemu.py"),
               "--arch", "aarch64", "--accel", "hvf", "--kernel", str(args.kernel),
               "--staging", str(args.staging), "--output", str(out),
               "--limine-cache", str(args.limine_cache), "--timeout", "90",
               "--cmdline", "console=ttyS0 init=/init init.console=/dev/tty0 init.exec=/bin/sdl-sws-test-init",
               "--qmp", str(qmp_path), "--input-devices"]
    log = (out / "harness.log").open("wb")
    child = subprocess.Popen(command, cwd=root, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    qmp = None
    try:
        deadline = time.monotonic() + 65
        while True:
            serial = (out / "serial.log").read_text(errors="replace") if (out / "serial.log").exists() else ""
            if "SDL_SWS_READY" in serial and qmp_path.exists():
                break
            if child.poll() is not None or "SDL_SWS_FAIL" in serial or "SCARLET_LOADER_SMOKE_FAIL" in serial:
                raise RuntimeError("Guest failed before display/input checks; inspect serial.log")
            if time.monotonic() >= deadline:
                raise RuntimeError("Guest did not report SDL_SWS_READY")
            time.sleep(0.1)
        qmp = socket.socket(socket.AF_UNIX)
        qmp.settimeout(5)
        qmp.connect(str(qmp_path))
        stream = qmp.makefile("rwb", buffering=0)
        greeting = json.loads(stream.readline())
        assert "QMP" in greeting
        commands = []
        def execute(name, arguments=None):
            message = {"execute": name}
            if arguments is not None: message["arguments"] = arguments
            stream.write((json.dumps(message) + "\n").encode())
            while True:
                reply = json.loads(stream.readline())
                if "error" in reply: raise RuntimeError(reply)
                if "return" in reply:
                    commands.append({"request": message, "response": reply})
                    (out / "qmp-checks.json").write_text(json.dumps(commands, indent=2) + "\n")
                    return reply["return"]
        execute("qmp_capabilities")
        time.sleep(0.5)
        screenshot = out / "native-sdl.ppm"
        execute("screendump", {"filename": str(screenshot)})
        # QEMU's P6 header has exactly four whitespace-delimited tokens.
        data = screenshot.read_bytes()
        header = data.split(b"\n", 3)
        assert header[0] == b"P6" and header[2] == b"255"
        width, height = map(int, header[1].split())
        pixels = header[3]
        assert len(pixels) == width * height * 3
        counts, points = {}, {}
        for name, color in [("red", (240, 32, 32)), ("green", (32, 220, 32)), ("blue", (32, 32, 240))]:
            locations = [i // 3 for i in range(0, len(pixels), 3) if tuple(pixels[i:i+3]) == color]
            counts[name] = len(locations)
            assert len(locations) >= 1000, f"Missing SDL {name} rectangle: {counts}"
            points[name] = (sum(i % width for i in locations) // len(locations),
                            sum(i // width for i in locations) // len(locations))
        x, y = points["green"]
        def input_events(events): execute("input-send-event", {"events": events})
        input_events([{"type": "abs", "data": {"axis": "x", "value": x * 32767 // (width - 1)}},
                      {"type": "abs", "data": {"axis": "y", "value": y * 32767 // (height - 1)}}])
        time.sleep(0.1)
        input_events([{"type": "btn", "data": {"button": "left", "down": True}}])
        time.sleep(0.1)
        input_events([{"type": "btn", "data": {"button": "left", "down": False}}])
        input_events([{"type": "key", "data": {"key": {"type": "qcode", "data": "a"}, "down": True}}])
        time.sleep(0.1)
        input_events([{"type": "key", "data": {"key": {"type": "qcode", "data": "a"}, "down": False}}])
        child.wait(timeout=15)
        result = json.loads((out / "result.json").read_text())
        serial = (out / "serial.log").read_text(errors="replace")
        assert child.returncode == 0 and result["result"] == "PASS"
        assert "SDL_SWS_INPUT_OK" in serial and "SDL_SWS_EXIT_OK" in serial
        report = {"result": "PASS", "screen": [width, height], "rendered_pixel_counts": counts,
                  "injected_click_pixel": [x, y], "real_sws": True, "native_sdl_driver": "scarlet",
                  "guest_keyboard_mouse": "a-down/a-up/left-click/motion", "qemu": result}
        (out / "display-input-result.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))
    except Exception as error:
        (out / "display-input-result.json").write_text(json.dumps({"result": "FAIL", "error": str(error)}, indent=2) + "\n")
        raise
    finally:
        if qmp is not None:
            qmp.close()
        if child.poll() is None:
            # Kill only this new process group, including QEMU, on exceptions.
            os.killpg(child.pid, signal.SIGTERM)
            try: child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
        log.close()
