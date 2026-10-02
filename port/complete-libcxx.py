#!/usr/bin/env python3
"""Replace only the no-ABI exception object, without editing LLVM checkout."""
import os,pathlib,shlex,subprocess
root=pathlib.Path(__file__).resolve().parent.parent
llvm=pathlib.Path(os.environ.get('EASYRPG_LLVM_SOURCE','/Users/petitstrawberry/Development/Rust/rust-scarlet/src/llvm-project'))
overlay=root/'evidence/native-compat/libcxx-overlay'
(overlay/'support/runtime').mkdir(parents=True,exist_ok=True)
source=(llvm/'libcxx/src/exception.cpp').read_text()
source='#include <__config>\n#if _LIBCPP_HAS_EXCEPTIONS\n#error Scarlet fallback requires an entirely no-exceptions native link\n#endif\n'+source
(overlay/'exception.cpp').write_text(source)
fallback=(llvm/'libcxx/src/support/runtime/exception_fallback.ipp').read_text()
old='''#warning uncaught_exception not yet implemented
  __libcpp_verbose_abort("uncaught_exceptions not yet implemented\\n");'''
assert fallback.count(old)==1
fallback=fallback.replace(old,'  // Every native C++ input is built without exceptions.\n  return 0;')
(overlay/'support/runtime/exception_fallback.ipp').write_text(fallback)
commands=subprocess.check_output(['ninja','-C',str(root/'build-libcxx'),'-t','commands'],text=True).splitlines()
command=next(shlex.split(c) for c in commands if ' -c ' in c and c.endswith('/libcxx/src/exception.cpp'))
obj=overlay/'exception.cpp.obj'
command[command.index('-o')+1]=str(obj)
command[command.index('-c')+1]=str(overlay/'exception.cpp')
command[command.index('-MF')+1]=str(overlay/'exception.d')
with (overlay/'build.log').open('w') as log:
    subprocess.run(command,cwd=root/'build-libcxx',stdout=log,stderr=subprocess.STDOUT,check=True)
subprocess.run(['llvm-ar','rcs',str(root/'build-libcxx/lib/libc++.a'),str(obj)],check=True)
