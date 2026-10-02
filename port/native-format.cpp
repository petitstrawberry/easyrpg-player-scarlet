// Reuse LLVM's freestanding printf/scanf engines, including binary128 %L.
// LLVM source headers retain Apache-2.0 WITH LLVM-exception licensing.
#include "src/stdio/printf_core/printf_main.h"
#include "src/stdio/scanf_core/scanf_main.h"
#include "src/stdio/scanf_core/string_reader.h"
#include <stdio.h>
#include <locale.h>
#include <errno.h>
#include <limits.h>
extern "C" {
float strtof(const char *,char **);
double strtod(const char *,char **);
long double strtold(const char *,char **);
float strtof_l(const char *s,char **e,locale_t) { return strtof(s,e); }
double strtod_l(const char *s,char **e,locale_t) { return strtod(s,e); }
long double strtold_l(const char *s,char **e,locale_t) { return strtold(s,e); }
int vsnprintf(char *s,size_t n,const char *f,va_list a) {
    if(!f || (n && !s)) { errno=EINVAL; return -1; }
    scarlet_format::internal::ArgList args(a);
    scarlet_format::printf_core::WriteBuffer<scarlet_format::printf_core::WriteMode::FILL_BUFF_AND_DROP_OVERFLOW> wb(s,n?n-1:0);
    scarlet_format::printf_core::Writer writer(wb);
    int r=scarlet_format::printf_core::printf_main(&writer,f,args);
    if(n)s[wb.buff_cur]=0;
    return r;
}
int snprintf(char *s,size_t n,const char *f,...) { va_list a;va_start(a,f);int r=vsnprintf(s,n,f,a);va_end(a);return r; }
int vsprintf(char *s,const char *f,va_list a) { return vsnprintf(s,(size_t)INT_MAX,f,a); }
int sprintf(char *s,const char *f,...) { va_list a;va_start(a,f);int r=vsprintf(s,f,a);va_end(a);return r; }
static int stream_write(scarlet_format::cpp::string_view s,void *target) {
    return fwrite(s.data(),1,s.size(),static_cast<FILE *>(target))==s.size()?0:-1;
}
int vfprintf(FILE *file,const char *f,va_list a) {
    if(!file || !f) { errno=EINVAL;return -1; }
    char buffer[1024];
    scarlet_format::internal::ArgList args(a);
    scarlet_format::printf_core::WriteBuffer<scarlet_format::printf_core::WriteMode::FLUSH_TO_STREAM> wb(buffer,sizeof buffer,stream_write,file);
    scarlet_format::printf_core::Writer writer(wb);
    int r=scarlet_format::printf_core::printf_main(&writer,f,args);
    if(wb.overflow_write({})<0)return -1;
    return r;
}
int fprintf(FILE *s,const char *f,...) { va_list a;va_start(a,f);int r=vfprintf(s,f,a);va_end(a);return r; }
int vprintf(const char *f,va_list a) { return vfprintf(stdout,f,a); }
int printf(const char *f,...) { va_list a;va_start(a,f);int r=vprintf(f,a);va_end(a);return r; }
int vasprintf(char **s,const char *f,va_list a) {
    if(!s) { errno=EINVAL;return -1; } *s=nullptr;
    va_list copy;va_copy(copy,a);int n=vsnprintf(nullptr,0,f,copy);va_end(copy);
    if(n<0)return -1;
    char *b=static_cast<char *>(malloc(static_cast<size_t>(n)+1));
    if(!b) { errno=ENOMEM;return -1; }
    int r=vsnprintf(b,static_cast<size_t>(n)+1,f,a);
    if(r!=n) { free(b);return -1; } *s=b;return n;
}
int asprintf(char **s,const char *f,...) { va_list a;va_start(a,f);int r=vasprintf(s,f,a);va_end(a);return r; }
int vsscanf(const char *s,const char *f,va_list a) {
    scarlet_format::internal::ArgList args(a);
    scarlet_format::scanf_core::StringReader reader(s,static_cast<size_t>(-1));
    return scarlet_format::scanf_core::scanf_main(&reader,f,args);
}
int sscanf(const char *s,const char *f,...) { va_list a;va_start(a,f);int r=vsscanf(s,f,a);va_end(a);return r; }
}
