#!/usr/bin/env python3
"""Audit the native-only Player link before setting Scarlet's dispatch mark."""
import hashlib,json,os,pathlib,subprocess,sys
root=pathlib.Path(__file__).resolve().parent.parent
out=root/'evidence/native-player';out.mkdir(parents=True,exist_ok=True)
source=root/'build-player/easyrpg-player'
binary=out/'easyrpg-player';binary.write_bytes(source.read_bytes());binary.chmod(0o755)
def audit(name,scarlet=False):
    result=subprocess.check_output([sys.executable,str(root/'Scarlet/tools/elf_audit.py'),
            '--machine','aarch64',*(['--scarlet'] if scarlet else []),str(binary)],text=True)
    (out/name).write_text(result);return json.loads(result)[0]
report=audit('elf-before-mark.json')
assert report['elf_type']=='EXEC' and report['osabi'] in (0,3)
assert not report['interpreter'] and not report['needed'] and not report['tls'] and not report['undefined_relocated_symbols']
raw=binary.read_bytes();marked=bytearray(raw);marked[7]=83;binary.write_bytes(marked)
after=audit('elf-audit.json',True)
assert after['osabi']==83
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
inputs=[root/'sysroot/lib'/x for x in ['libSDL2.a','liblcf.a','libiconv.a','libinih.a','libpng.a','libz.a','libpixman-1.a','libfmt.a','libc++.a','libscarlet_compat.a','libscarlet_float.a','scarlet-main.o']]
inputs += [root/'target/aarch64-unknown-scarlet/release'/x for x in ['libscarlet_c.a','libsws_client_c.a']]
inputs += [pathlib.Path(os.environ['SCARLET_RUST_TOOLCHAIN'])/'lib/rustlib/aarch64-unknown-scarlet/lib/scarlet-crt0.o']
(out/'osabi-mark.json').write_text(json.dumps({'before':report['osabi'],'after':83,
  'reason':'Explicit native Scarlet CRT, libc/C++/SDL2 and native rebuilt dependencies; generic LLD inherits GNU retained-section metadata from native Rust std',
  'changed_offsets':[i for i,(a,b) in enumerate(zip(raw,marked)) if a!=b],
  'raw_sha256':hashlib.sha256(raw).hexdigest()},indent=2)+'\n')
(out/'result.json').write_text(json.dumps({'scope':'Minimal native EasyRPG Player 0.8.1, software SDL, no audio/ICU/Maniacs Unicode regex',
  'elf':after,'binary_sha256':sha(binary),'native_inputs_sha256':{str(p.relative_to(root)) if p.is_relative_to(root) else str(p):sha(p) for p in inputs},'guest_execution':'PENDING'},indent=2)+'\n')
print(binary)
