#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Audit the separately linked native audio probe before setting Scarlet OSABI."""
import hashlib,json,pathlib,subprocess,sys
root=pathlib.Path(__file__).resolve().parent.parent
out=root/'evidence/native-audio';out.mkdir(parents=True,exist_ok=True)
raw=(root/'build-player-ui/scarlet-audio-probe').read_bytes()
binary=out/'scarlet-audio-probe';binary.write_bytes(raw);binary.chmod(0o755)
def audit(name,native=False):
    text=subprocess.check_output([sys.executable,str(root/'Scarlet/tools/elf_audit.py'),
        '--machine','aarch64',*(['--scarlet']if native else []),str(binary)],text=True)
    (out/name).write_text(text);return json.loads(text)[0]
before=audit('probe-elf-before-mark.json')
assert before['elf_type']=='EXEC' and before['osabi']in(0,3)
assert not any(before[k]for k in ['interpreter','needed','tls','undefined_relocated_symbols'])
marked=bytearray(raw);marked[7]=83;binary.write_bytes(marked)
after=audit('probe-elf-audit.json',True)
(out/'probe-build.json').write_text(json.dumps({'elf':after,
    'binary_sha256':hashlib.sha256(marked).hexdigest(),
    'raw_sha256':hashlib.sha256(raw).hexdigest(),
    'changed_offsets':[i for i,(a,b)in enumerate(zip(raw,marked))if a!=b],
    'link':'Same native EasyRPG object library and CRT as the ScarletUI Player',
    'guest_execution':'PENDING'},indent=2)+'\n')
print(binary)
