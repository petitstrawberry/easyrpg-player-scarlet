#!/usr/bin/env python3
"""Build bounded native C++ evidence without borrowing host runtimes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent.parent
deps = "--deps" in sys.argv
sws = "--sws" in sys.argv
cxx = "--cxx" in sys.argv
deps = deps or sws
source = root / ("port/native-sws-probe.cpp" if sws else "port/native-deps-probe.cpp" if deps else "port/native-probe.cpp")
out = root / ("evidence/native-sws" if sws else "evidence/native-deps" if deps else "evidence/native-probe")
if cxx:
    source, out = root / "port/native-cxx-probe.cpp", root / "evidence/native-cxx"
out.mkdir(parents=True, exist_ok=True)
cc = os.environ["SCARLET_PROBE_CC"]
sysroot = Path(os.environ["SCARLET_RUST_TOOLCHAIN"])
resource = subprocess.check_output([cc, "-print-resource-dir"], text=True).strip()
environment = os.environ.copy()
for name in ("CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "OBJC_INCLUDE_PATH"):
    environment.pop(name, None)
commands = []

def run(command, filename, required=True):
    command = [str(x) for x in command]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, env=environment)
    (out / filename).write_text(result.stdout)
    commands.append({"command": command, "exit_code": result.returncode, "log": filename})
    (out / "commands.json").write_text(json.dumps(commands, indent=2) + "\n")
    if required and result.returncode:
        sys.exit(f"Failed: {filename}:\n{result.stdout}")
    return result

flags = ["-target", "aarch64-none-elf", "-std=c++17", "-ffreestanding",
         "-fno-builtin", "-fno-stack-protector", "-fno-exceptions", "-fno-rtti",
         "-nostdinc", "-isystem", resource + "/include", "-isystem",
         root / "Scarlet/user/lib/scarlet-libc/include", "-I", root / "Player/src",
         "-O2", "-Wall", "-Wextra", "-Werror"]
obj = out / "native-probe.o"
binary = out / ("sdl2-native-sws-probe" if sws else "easyrpg-native-deps" if deps else "easyrpg-native-probe")
if cxx: binary = out / "native-cxx-probe"
crt = sysroot / "lib/rustlib/aarch64-unknown-scarlet/lib/scarlet-crt0.o"
libc = root / "target/aarch64-unknown-scarlet/release/libscarlet_c.a"
libraries = []
if deps:
    flags += ["-I", root / "sysroot/include/SDL2", "-I", root / "sysroot/include", "-DUSING_GENERATED_CONFIG_H"]
    flags += ["-I", root / "Scarlet/user/lib/sws-client-c/include"]
    libraries = [root / "build-sdl2-native/libSDL2.a"]
    if not sws:
        libraries += [root / "sysroot/lib/libinih.a"]
    libraries += [root / "target/aarch64-unknown-scarlet/release/libsws_client_c.a"]
if cxx:
    flags = ["-isystem", root / "build-libcxx/include/c++/v1", *flags]
    libraries += [root / "build-libcxx/lib/libc++.a"]
    libraries += [root / "sysroot/lib/scarlet-main.o"]
libraries += [root / "sysroot/lib/libscarlet_compat.a", root / "sysroot/lib/libscarlet_float.a"]
run([cc, *flags, "-c", source, "-o", obj], "compile.log")
run(["ld.lld", "--gc-sections", "--no-undefined", "-static", "-e", "_start",
     "-z", "max-page-size=4096", "--fix-cortex-a53-843419",
     "-Map=" + str(out / "link.map"), *( ["--wrap=main"] if cxx else [] ), crt, obj, "--start-group", *libraries, libc, "--end-group", "-o", binary], "link.log")
# The generic host linker inherits GNU OSABI from std's retained native
# .init_array entry (SHF_GNU_RETAIN). It does not select the Scarlet dispatcher.
# Check the raw output, then identify this explicitly native link as Scarlet,
# as Scarlet rustc does after linking. Never apply this to a Linux executable.
raw_audit = run([sys.executable, root / "Scarlet/tools/elf_audit.py", "--machine",
                 "aarch64", binary], "elf-before-mark.json")
raw_report = json.loads(raw_audit.stdout)[0]
assert raw_report["elf_type"] == "EXEC" and raw_report["osabi"] in (0, 3)
assert raw_report["interpreter"] is None and not raw_report["needed"]
assert not raw_report["tls"] and not raw_report["undefined_relocated_symbols"]
unmarked = binary.read_bytes()
marked = bytearray(unmarked)
marked[7] = 0x53
binary.write_bytes(marked)
(out / "osabi-mark.json").write_text(json.dumps({
    "reason": "Native Scarlet CRT + C++ object + freshly built native Rust libc; generic LLD inherited GNU metadata from native std's retained init_array",
    "before": raw_report["osabi"], "after": 0x53,
    "changed_offsets": [i for i, (a, b) in enumerate(zip(unmarked, marked)) if a != b],
    "unmarked_sha256": hashlib.sha256(unmarked).hexdigest(),
    "crt_sha256": hashlib.sha256(crt.read_bytes()).hexdigest(),
    "libc_sha256": hashlib.sha256(libc.read_bytes()).hexdigest(),
}, indent=2) + "\n")
audit = run([sys.executable, root / "Scarlet/tools/elf_audit.py", "--machine",
             "aarch64", "--scarlet", binary], "elf-audit.json")
report = json.loads(audit.stdout)[0]
assert report["interpreter"] is None and not report["needed"]
assert not report["undefined_relocated_symbols"]
assert report["osabi"] == 0x53, report
if not deps and not cxx:
    run([cc, *flags, "-c", root / "port/std-probe.cpp", "-o", out / "std-probe.o"],
        "std-probe.log", required=False)
    run([cc, *flags, "-c", root / "Player/src/rect.cpp", "-o", out / "rect.o"],
        "player-rect.log", required=False)
inputs = {str(p.relative_to(root)) if p.is_relative_to(root) else str(p):
          hashlib.sha256(p.read_bytes()).hexdigest()
          for p in (crt, libc, source, *libraries,
                    root / "Player/src/bitmapfont_glyph.h", binary)}
(out / "result.json").write_text(json.dumps({
    "scope": "Native libc++ string/vector/chrono and float ABI; NOT Player" if cxx else "Native SDL2 SWS window/render/input; NOT Player" if sws else "Native SDL2 dummy renderer/thread/timer + inih; NOT Player" if deps else "C++ constructor/main, one upstream glyph header, native libc; NOT Player",
    "elf": report, "sha256": inputs, "guest_execution": "pending",
}, indent=2) + "\n")
print(f"Native probe built and audited: {binary}")
