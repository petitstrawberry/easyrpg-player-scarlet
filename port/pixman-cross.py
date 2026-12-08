#!/usr/bin/env python3
"""Generate a workspace-only Meson cross file. Never search host packages."""
import os, pathlib, shutil, subprocess
root=pathlib.Path(__file__).resolve().parent.parent
cc=os.environ['SCARLET_PROBE_CC']
resource=subprocess.check_output([cc,'-print-resource-dir'],text=True).strip()
rust=pathlib.Path(os.environ['SCARLET_RUST_TOOLCHAIN'])
args=['-target','aarch64-none-elf','-fPIC','-ffreestanding','-fno-stack-protector','-nostdinc',
      '-isystem',str(root/'ScarletSDK/scarlet-libc/include'),'-isystem',resource+'/include']
links=['-nostdlib','-static','-fuse-ld=lld','-Wl,-e,_start','-Wl,-z,max-page-size=4096',
       str(rust/'lib/rustlib/aarch64-unknown-scarlet/lib/scarlet-crt0.o'),'-Wl,--start-group',
       str(root/'sysroot/lib/libscarlet_compat.a'),str(root/'sysroot/lib/libscarlet_float.a'),
       str(root/'target/aarch64-unknown-scarlet/release/libscarlet_c.a'),'-Wl,--end-group']
text=f'''[binaries]
c = {[cc]+args!r}
ar = {shutil.which('llvm-ar')!r}
strip = {shutil.which('llvm-strip')!r}
pkg-config = {shutil.which('false')!r}
[host_machine]
system = 'scarlet'
cpu_family = 'aarch64'
cpu = 'aarch64'
endian = 'little'
[properties]
needs_exe_wrapper = true
[built-in options]
b_staticpic = true
c_link_args = {links!r}
'''
(root/'build-support/pixman-cross.ini').write_text(text)
