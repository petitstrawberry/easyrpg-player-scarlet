#!/usr/bin/env python3
"""Audit and preserve the separate native ScarletUI Player, including input hashes."""
import hashlib, json, os, pathlib, subprocess, sys
root=pathlib.Path(__file__).resolve().parent.parent
out=root/'evidence/native-player-ui';out.mkdir(parents=True,exist_ok=True)
binary=out/'easyrpg-player';raw=(root/'build-player-ui/easyrpg-player').read_bytes()
binary.write_bytes(raw);binary.chmod(0o755)
def audit(filename,scarlet=False):
    text=subprocess.check_output([sys.executable,str(root/'Scarlet/tools/elf_audit.py'),
        '--machine','aarch64',*(['--scarlet']if scarlet else[]),str(binary)],text=True)
    (out/filename).write_text(text);return json.loads(text)[0]
before=audit('elf-before-mark.json')
assert before['elf_type']=='EXEC'and before['osabi']in(0,3)
assert not any(before[k]for k in ['interpreter','needed','tls','undefined_relocated_symbols'])
marked=bytearray(raw);marked[7]=83;binary.write_bytes(marked)
after=audit('elf-audit.json',True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
project=pathlib.Path(os.environ.get('EASYRPG_EXISTING_PROJECT','/Users/petitstrawberry/Development/Rust/Scarlet/projects/aarch64-limine-full'))
cache=project/'.scarlet/cache/target/774b428ec77818cc/aarch64-unknown-scarlet/release/deps'
inputs=[root/'build-player-ui-bridge/libeasyrpg_scarlet_ui.a',root/'port/scarlet-ui/bridge.rs']
inputs += [root/'port/scarlet-ui/audio.rs', root/'sysroot/lib/libspeexdsp.a', root/'sysroot/lib/libmpg123.a']
inputs += [root/'build-player-ui-bridge'/n for n in ['libsas_protocol.rlib','libsas_client.rlib']]
inputs += [root/'Scarlet/user/lib/sas-client/src'/n for n in ['lib.rs','client.rs','stream.rs','os.rs']]
inputs += [root/'Scarlet/user/lib/sas-protocol/src/lib.rs',root/'port/native-cxxabi.c']
inputs += [root/'Player-scarlet-ui/src/platform/scarlet_ui'/n for n in ['scarlet_audio.cpp','scarlet_audio.h','ui.cpp','ui.h']]
inputs += [root/'build-player-ui-bridge'/n for n in ['libscarlet_ui_renderer_sgfx.rlib','libscarlet_ui_platform_sws.rlib']]
inputs += [root/'deps/scarlet-ui-display/renderer/src'/n for n in ['scaled_buffer.rs','lib.rs','lowering.rs']]
inputs += [root/'sysroot/lib'/n for n in ['liblcf.a','libiconv.a','libinih.a','libpng.a','libz.a','libpixman-1.a','libfmt.a','libc++.a','libscarlet_compat.a','libscarlet_float.a','scarlet-main.o']]
inputs += [root/'target/aarch64-unknown-scarlet/release/libscarlet_c.a']
inputs += [cache/n for n in ['libscarlet_ui_core-f2ef6ecda7a3f9f0.rlib','libsws_client-1307fbcef21c29d1.rlib',
    'libsws_protocol-218cb9e9ae8a8410.rlib','libsgfx_core-02dd28754fc4886f.rlib','libsgfx-ffa127204f2a7c6e.rlib']]
inputs += [pathlib.Path(os.environ['SCARLET_RUST_TOOLCHAIN'])/'lib/rustlib/aarch64-unknown-scarlet/lib/scarlet-crt0.o']
(out/'result.json').write_text(json.dumps({'scope':'Native EasyRPG 0.8.1 ScarletUI SWS/SGFX display and SAS audio (WAV/MP3/FM MIDI)',
    'elf':after,'binary_sha256':sha(binary),'native_inputs_sha256':{str(p):sha(p)for p in inputs},
    'ScarletUI_revision':'e6e00f11c95de371057899ec05b7a832d04adc7f','guest_execution':'PENDING'},indent=2)+'\n')
(out/'osabi-mark.json').write_text(json.dumps({'before':before['osabi'],'after':83,
    'reason':'Native Scarlet CRT/libc/libc++/ScarletUI crates and native dependencies only; generic LLD retains GNU metadata OSABI',
    'raw_sha256':hashlib.sha256(raw).hexdigest(),'changed_offsets':[i for i,(a,b)in enumerate(zip(raw,marked))if a!=b]},indent=2)+'\n')
print(binary)
