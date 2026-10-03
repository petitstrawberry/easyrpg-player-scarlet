#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Audit both unified native executables before assigning Scarlet OSABI."""
import hashlib,json,pathlib,subprocess,sys,os
root=pathlib.Path(__file__).resolve().parent.parent
out=root/'evidence/native-player-unified';out.mkdir(parents=True,exist_ok=True)
source=pathlib.Path(os.environ.get('EASYRPG_UNIFIED_SOURCE',str(root/'Player')))
result={'scope':'One native Player; EASYRPG_UI=scarletui|sdl2, EASYRPG_AUDIO=sas|off',
    'source_revision':subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip(),
    'guest_execution':'PENDING','binaries':{}}
for name in ['easyrpg-player','scarlet-audio-probe']:
    raw=(root/'build-player-unified'/name).read_bytes();binary=out/name
    binary.write_bytes(raw);binary.chmod(0o755)
    def audit(native=False):
        data=subprocess.check_output([sys.executable,str(root/'Scarlet/tools/elf_audit.py'),
            '--machine','aarch64',*(['--scarlet']if native else []),str(binary)],text=True)
        (out/(name+('-elf-native.json'if native else'-elf-before-mark.json'))).write_text(data)
        return json.loads(data)[0]
    before=audit();assert before['osabi']in(0,3)and before['elf_type']=='EXEC'
    assert not any(before[k]for k in ['interpreter','needed','tls','undefined_relocated_symbols'])
    marked=bytearray(raw);marked[7]=83;binary.write_bytes(marked);after=audit(True)
    result['binaries'][name]={'sha256':hashlib.sha256(marked).hexdigest(),'elf':after,
        'changed_offsets':[i for i,(a,b)in enumerate(zip(raw,marked))if a!=b]}
inputs=[root/'build-player-ui-bridge/libeasyrpg_scarlet_ui.a']
inputs+=[root/'sysroot/lib'/n for n in ['libSDL2.a','libsws_client_c.a','liblcf.a','libiconv.a','libfmt.a',
    'libc++.a','libscarlet_compat.a','libscarlet_float.a','libmpg123.a','libspeexdsp.a']]
result['native_inputs_sha256']={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in inputs}
(out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({n:d['sha256']for n,d in result['binaries'].items()},indent=2))
