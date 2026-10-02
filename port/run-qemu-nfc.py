#!/usr/bin/env python3
"""Pack Mac Unicode game filenames as NFC, matching liblcf's decoded names."""
import importlib.util, pathlib, sys, unicodedata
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
sys.exit(loader.main())
