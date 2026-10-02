#!/usr/bin/env python3
"""Audit a native-only liblcf test tool before Scarlet's OSABI dispatch mark."""
import hashlib,json,pathlib,subprocess,sys
root=pathlib.Path(__file__).resolve().parent.parent
out=root/'evidence/native-fixture';out.mkdir(parents=True,exist_ok=True)
raw=(root/'build-fixture/fixture-tool').read_bytes()
binary=out/'fixture-tool';binary.write_bytes(raw);binary.chmod(0o755)
def audit(name,native=False):
    text=subprocess.check_output([sys.executable,str(root/'Scarlet/tools/elf_audit.py'),'--machine','aarch64',*(['--scarlet']if native else []),str(binary)],text=True)
    (out/name).write_text(text);return json.loads(text)[0]
r=audit('elf-before-mark.json');assert r['osabi'] in (0,3) and not r['interpreter'] and not r['needed'] and not r['tls'] and not r['undefined_relocated_symbols']
marked=bytearray(raw);marked[7]=83;binary.write_bytes(marked)
r=audit('elf-audit.json',True);assert r['osabi']==83
(out/'osabi-mark.json').write_text(json.dumps({'changed_offsets':[i for i,(a,b)in enumerate(zip(raw,marked))if a!=b],'raw_sha256':hashlib.sha256(raw).hexdigest(),'reason':'Explicit native CRT and native C++/liblcf archives, same audited link as Player'},indent=2)+'\n')
