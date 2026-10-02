#!/usr/bin/env python3
"""Pack Mac Unicode game filenames as NFC, matching liblcf's decoded names."""
import importlib.util, pathlib, sys, unicodedata, os, json
root = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('scarlet_loader_smoke', root/'Scarlet/tools/loader-smoke/run-qemu.py')
loader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loader)
original_entry = loader.archive_entry
original_pack = loader.create_initramfs
def entry(archive, name, mode, content, inode):
    original_entry(archive, unicodedata.normalize('NFC', name), mode, content, inode)
def pack(staging, destination):
    # Reject collisions rather than overwrite two distinct host entries.
    names = [unicodedata.normalize('NFC', p.relative_to(staging).as_posix()) for p in staging.rglob('*')]
    if len(names) != len(set(names)):
        raise ValueError('Unicode normalization causes an archive filename collision')
    original_pack(staging, destination)
loader.archive_entry = entry
loader.create_initramfs = pack
original_run = loader.run_guest
def run(command, output, timeout):
    wav = os.environ.get('EASYRPG_QEMU_AUDIO_WAV')
    if wav:
        wav = pathlib.Path(wav).resolve()
        if wav.exists():raise ValueError('Audio evidence must use a fresh WAV path')
        command += ['-audiodev', f'wav,id=easyrpg-audio,path={loader.qemu_filename(wav)},out.frequency=48000,out.channels=2',
                    '-device', 'virtio-sound-pci,audiodev=easyrpg-audio,streams=1']
        commands = json.loads((output/'commands.json').read_text())
        commands['qemu'] = command
        (output/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
    return original_run(command, output, timeout)
loader.run_guest = run
sys.exit(loader.main())
