/* C/POSIX locale adapters for the isolated native prototype. No host ABI. */
#include <locale.h>
#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/statvfs.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
int statvfs(const char *path,struct statvfs *s) { (void)path;(void)s;errno=ENOSYS;return -1; }
int fstatvfs(int fd,struct statvfs *s) { (void)fd;(void)s;errno=ENOSYS;return -1; }
int fchmodat(int fd,const char *path,mode_t mode,int flags) {
    if(flags) { errno=ENOTSUP;return -1; }
    int file=openat(fd,path,O_RDONLY); if(file<0)return -1;
    int result=fchmod(file,mode),saved=errno;close(file);errno=saved;return result;
}
int truncate(const char *path,off_t size) {
    if(size<0) { errno=EINVAL;return -1; }
    int file=open(path,O_WRONLY); if(file<0)return -1;
    int result=ftruncate(file,size),saved=errno;close(file);errno=saved;return result;
}
long pathconf(const char *path,int name) {
    struct stat st; if(stat(path,&st)<0)return -1;
    if(name==_PC_PATH_MAX)return PATH_MAX;
    errno=EINVAL;return -1;
}
int unlinkat(int fd,const char *path,int flags) {
    if(!path) { errno=EFAULT;return -1; }
    if(flags & ~AT_REMOVEDIR) { errno=EINVAL;return -1; }
    if(fd!=AT_FDCWD && *path!='/') { errno=ENOTSUP;return -1; }
    return flags & AT_REMOVEDIR?rmdir(path):unlink(path);
}

struct scarlet_locale { unsigned int identity; };
static struct scarlet_locale c_locale = {0x434c4f43};
static char c_name[] = "C", empty[] = "", decimal[] = ".";
static struct lconv c_conventions = {
    decimal, empty, empty, empty, empty, empty, empty, empty, empty, empty,
    CHAR_MAX, CHAR_MAX, CHAR_MAX, CHAR_MAX, CHAR_MAX, CHAR_MAX, CHAR_MAX,
    CHAR_MAX, CHAR_MAX, CHAR_MAX, CHAR_MAX, CHAR_MAX, CHAR_MAX, CHAR_MAX
};
static pthread_once_t locale_once = PTHREAD_ONCE_INIT;
static pthread_key_t locale_key;
static int locale_key_error;
static void make_key(void) { locale_key_error = pthread_key_create(&locale_key, NULL); }
static int valid(locale_t l) { return l == &c_locale || l == LC_GLOBAL_LOCALE; }
static const char *environment_locale(int category) {
    static const char *names[] = {"LC_CTYPE", "LC_NUMERIC", "LC_TIME", "LC_COLLATE", "LC_MONETARY", "LC_MESSAGES"};
    const char *name = getenv("LC_ALL");
    if ((!name || !*name) && category != LC_ALL) name = getenv(names[category]);
    if (!name || !*name) name = getenv("LANG");
    return name && *name ? name : "C";
}
static int supported(const char *name) { return !strcmp(name, "C") || !strcmp(name, "POSIX"); }
char *setlocale(int category, const char *name) {
    if (category < 0 || category > LC_ALL) { errno = EINVAL; return NULL; }
    if (!name) return c_name;
    if (!*name) {
        if (category == LC_ALL) {
            for (int c = 0; c < LC_ALL; ++c)
                if (!supported(environment_locale(c))) { errno = ENOENT; return NULL; }
            name = "C";
        } else name = environment_locale(category);
    }
    if (!supported(name)) { errno = ENOENT; return NULL; }
    return c_name;
}
struct lconv *localeconv(void) { return &c_conventions; }
locale_t newlocale(int mask, const char *name, locale_t base) {
    if ((mask & ~LC_ALL_MASK) || mask < 0 || !name || (base && base != &c_locale)) {
        errno = EINVAL; return NULL;
    }
    if (!*name) {
        for (int c = 0; c < LC_ALL; ++c)
            if ((mask & (1 << c)) && !supported(environment_locale(c))) { errno = ENOENT; return NULL; }
    } else if (!supported(name)) { errno = ENOENT; return NULL; }
    return &c_locale;
}
locale_t duplocale(locale_t l) { if (!valid(l)) { errno = EINVAL; return NULL; } return &c_locale; }
void freelocale(locale_t l) { (void)l; /* immutable singleton, no owned resources */ }
locale_t uselocale(locale_t l) {
    int error = pthread_once(&locale_once, make_key);
    if (!error) error = locale_key_error;
    if (error) { errno = error; return NULL; }
    locale_t old = (locale_t)pthread_getspecific(locale_key);
    if (!old) old = LC_GLOBAL_LOCALE;
    if (l) {
        if (!valid(l)) { errno = EINVAL; return NULL; }
        error = pthread_setspecific(locale_key, l);
        if (error) { errno = error; return NULL; }
    }
    return old;
}
#define CTYPE_L(name) int name##_l(int c, locale_t l) { (void)l; return name(c); }
CTYPE_L(isalnum) CTYPE_L(isalpha) CTYPE_L(isblank) CTYPE_L(iscntrl)
CTYPE_L(isdigit) CTYPE_L(isgraph) CTYPE_L(islower) CTYPE_L(isprint)
CTYPE_L(ispunct) CTYPE_L(isspace) CTYPE_L(isupper) CTYPE_L(isxdigit)
CTYPE_L(tolower) CTYPE_L(toupper)
long long strtoll_l(const char *s, char **e, int b, locale_t l) { (void)l; return strtoll(s,e,b); }
unsigned long long strtoull_l(const char *s, char **e, int b, locale_t l) { (void)l; return strtoull(s,e,b); }
int strcoll(const char *a, const char *b) { return strcmp(a,b); }
int strcoll_l(const char *a, const char *b, locale_t l) { (void)l; return strcoll(a,b); }
size_t strxfrm(char *d, const char *s, size_t n) {
    size_t length = strlen(s);
    if (n) { size_t copy = length < n ? length : n; memcpy(d,s,copy); if (length < n) d[length] = 0; }
    return length;
}
size_t strxfrm_l(char *d, const char *s, size_t n, locale_t l) { (void)l; return strxfrm(d,s,n); }
int strerror_r(int error, char *out, size_t size) {
    const char *text=strerror(error); size_t n=strlen(text);
    if(!out || !size)return ERANGE;
    if(n>=size) { memcpy(out,text,size-1);out[size-1]=0;return ERANGE; }
    memcpy(out,text,n+1);return 0;
}
int fgetpos(FILE *f, fpos_t *p) { if (!p) { errno=EINVAL; return -1; } off_t o=ftello(f); if(o<0)return -1; *p=o; return 0; }
int fsetpos(FILE *f, const fpos_t *p) { if (!p) { errno=EINVAL; return -1; } return fseeko(f,*p,SEEK_SET); }
void setbuf(FILE *f,char *buffer) { (void)setvbuf(f,buffer,buffer?_IOFBF:_IONBF,BUFSIZ); }
void perror(const char *prefix) {
    int error=errno;
    if(prefix && *prefix)fprintf(stderr,"%s: ",prefix);
    fprintf(stderr,"%s\n",strerror(error));errno=error;
}

static const char *days[] = {"Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"};
static const char *months[] = {"January","February","March","April","May","June","July","August","September","October","November","December"};
/* Common C-locale calendar directives; ISO-week directives return ENOTSUP.
   Time zone remains UTC, like native libc. */
size_t strftime(char *out, size_t size, const char *format, const struct tm *t) {
    size_t used=0;
    while (*format) {
        char buf[100]; const char *s=buf; size_t n=1; buf[0]=*format++;
        if (buf[0]=='%' && *format) {
            char spec=*format++;
            if ((spec=='E' || spec=='O') && *format) spec=*format++;
            int value=0, width=2; char pad='0'; const char *nested=NULL;
            switch(spec) {
            case '%': buf[0]='%'; break;
            case 'n': buf[0]='\n'; break; case 't': buf[0]='\t'; break;
            case 'a': case 'A': s=(t->tm_wday>=0 && t->tm_wday<7)?days[t->tm_wday]:"?"; n=strlen(s); if(spec=='a' && n>3)n=3; break;
            case 'b': case 'h': case 'B': s=(t->tm_mon>=0 && t->tm_mon<12)?months[t->tm_mon]:"?"; n=strlen(s); if(spec!='B' && n>3)n=3; break;
            case 'p': s=t->tm_hour<12?"AM":"PM"; n=2; break;
            case 'Z': s="UTC"; n=3; break; case 'z': s="+0000"; n=5; break;
            case 'c': nested="%a %b %e %H:%M:%S %Y"; break;
            case 'x': case 'D': nested="%m/%d/%y"; break;
            case 'X': case 'T': nested="%H:%M:%S"; break;
            case 'r': nested="%I:%M:%S %p"; break;
            case 'R': nested="%H:%M"; break; case 'F': nested="%Y-%m-%d"; break;
            case 'C': value=(t->tm_year+1900)/100; goto number;
            case 'd': value=t->tm_mday; goto number;
            case 'e': value=t->tm_mday; pad=' '; goto number;
            case 'H': value=t->tm_hour; goto number;
            case 'I': value=t->tm_hour%12; if(!value)value=12; goto number;
            case 'j': value=t->tm_yday+1; width=3; goto number;
            case 'm': value=t->tm_mon+1; goto number;
            case 'M': value=t->tm_min; goto number;
            case 'S': value=t->tm_sec; goto number;
            case 'u': value=t->tm_wday?t->tm_wday:7; width=1; goto number;
            case 'w': value=t->tm_wday; width=1; goto number;
            case 'U': value=(t->tm_yday+7-t->tm_wday)/7; goto number;
            case 'W': value=(t->tm_yday+7-(t->tm_wday+6)%7)/7; goto number;
            case 'y': value=(t->tm_year+1900)%100; goto number;
            case 'Y': value=t->tm_year+1900; width=4; goto number;
            default: errno=ENOTSUP; return 0;
            }
            if(nested) { n=strftime(buf,sizeof buf,nested,t); if(!n)return 0; }
            goto append;
        number:;
            int result=snprintf(buf,sizeof buf,pad=='0'?"%0*d":"%*d",width,value);
            if(result<0 || (size_t)result>=sizeof buf)return 0;
            n=(size_t)result;
        }
    append:
        if(n>=size || used>=size-n) { if(size)out[0]=0; return 0; }
        memcpy(out+used,s,n); used+=n;
    }
    if(!size)return 0;
    out[used]=0; return used;
}
size_t strftime_l(char *s,size_t n,const char *f,const struct tm *t,locale_t l) { (void)l; return strftime(s,n,f,t); }
