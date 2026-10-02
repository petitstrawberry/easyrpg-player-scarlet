#include <algorithm>
#include <chrono>
#include <string>
#include <vector>
#include <fstream>
#include <sstream>
#include <iomanip>
#include <locale>
#include <locale.h>
#include <limits.h>
#include <pthread.h>
#include <setjmp.h>
#include <thread>
#include <atomic>
#include <string.h>
#include <exception>
#include <stdlib.h>
#include <stdio.h>
#include <errno.h>
#include <unistd.h>
#define CHECK(x) do { if (!(x)) { FILE *f=fopen("/tmp/cxx-progress.txt", "ab"); if(f) {fprintf(f,"CXX_FAIL line=%d\n",__LINE__);fclose(f);} return __LINE__; } } while(0)
static void *locale_thread(void *locale) {
    if (uselocale(nullptr)!=LC_GLOBAL_LOCALE) return (void *)1;
    if (uselocale((locale_t)locale)!=LC_GLOBAL_LOCALE) return (void *)2;
    return uselocale(nullptr)==locale?nullptr:(void *)3;
}
static std::atomic<int> construction_count{0};
struct Shared {
    Shared() { ++construction_count; std::this_thread::sleep_for(std::chrono::milliseconds(10)); }
};
static Shared &shared() { static Shared value; return value; }
struct Finalized {
    ~Finalized() { FILE *f=fopen("/tmp/cxx-progress.txt","ab");if(f) {fputs("CXX_FINALIZER_OK\n",f);fclose(f);} }
};
static void initialize_finalizer() { static Finalized value; }
extern "C" int main() {
    CHECK(std::uncaught_exceptions()==0);
    auto begin = std::chrono::steady_clock::now();
    std::string text(200, 'x'); // heap-backed, copy, append and destruction
    std::vector<std::string> values { text, "Scarlet", "EasyRPG" };
    values.push_back(values[0] + " native");
    std::sort(values.begin(), values.end());
    CHECK(values[0] == "EasyRPG" && values[1] == "Scarlet");
    CHECK(values[3].size() == 207);
    CHECK(div(-17, 5).quot == -3 && div(-17, 5).rem == -2);
    CHECK(ldiv(0x100000003L, 2).quot == 0x80000001L);
    CHECK(lldiv(-0x100000003LL, 2).rem == -1);
    char *end;
    errno = 0;
    CHECK(strtod("  -0x1.8p+2rest", &end) == -6.0 && std::string(end) == "rest" && errno == 0);
    CHECK(strtof("1.25end", &end) == 1.25f && std::string(end) == "end");
    CHECK(strtod("Inf", nullptr) == __builtin_inf());
    CHECK(__builtin_isnan(strtod("nan(payload)", &end)) && *end == 0);
    CHECK(strtold("1.0000000000000000000000000000000002", nullptr) > 1.0L);
    long double tiny = strtold("1e-4000", &end);
    CHECK(tiny > 0 && tiny < 1e-3999L && *end == 0); // binary128, never narrowed
    errno = 0;
    CHECK(strtod("1e9999", nullptr) == __builtin_inf() && errno == ERANGE);
    errno = 0;
    CHECK(strtod("1e-9999", nullptr) == 0.0 && errno == ERANGE);
    std::size_t consumed;
    CHECK(std::stod("2.5tail", &consumed) == 2.5 && consumed == 3);
    CHECK(std::chrono::steady_clock::now() >= begin);
    std::atomic<bool> start{false};
    std::thread a([&]{while(!start.load())std::this_thread::yield();(void)shared();});
    std::thread b([&]{while(!start.load())std::this_thread::yield();(void)shared();});
    start=true;a.join();b.join();CHECK(construction_count==1);
    initialize_finalizer();
    jmp_buf jump; int jump_value=setjmp(jump);
    if(!jump_value)longjmp(jump,37);
    CHECK(jump_value==37);
    jump_value=setjmp(jump);if(!jump_value)longjmp(jump,0);CHECK(jump_value==1);
    CHECK(std::locale::classic().name()=="C");
    CHECK(setlocale(LC_ALL,"POSIX") && !strcmp(setlocale(LC_ALL,nullptr),"C"));
    errno=0; CHECK(!newlocale(LC_ALL_MASK,"ja_JP.UTF-8",nullptr) && errno==ENOENT);
    locale_t locale=newlocale(LC_ALL_MASK,"C",nullptr);
    CHECK(locale && localeconv()->frac_digits==CHAR_MAX);
    CHECK(uselocale(nullptr)==LC_GLOBAL_LOCALE);
    pthread_t thread; void *thread_result=(void *)99;
    CHECK(pthread_create(&thread,nullptr,locale_thread,locale)==0);
    CHECK(pthread_join(thread,&thread_result)==0 && !thread_result);
    CHECK(uselocale(nullptr)==LC_GLOBAL_LOCALE); // child selection is thread-local
    char buffer[128];
    CHECK(snprintf(buffer,sizeof buffer,"%.34Lf",strtold("1.0000000000000000000000000000000002",nullptr))==36);
    CHECK(std::string(buffer)=="1.0000000000000000000000000000000002");
    double decimal; int integer, consumed_count=0;
    CHECK(sscanf(" -27 2.5 tail","%d %lf%n",&integer,&decimal,&consumed_count)==2);
    CHECK(integer==-27 && decimal==2.5 && consumed_count==8);
    std::ostringstream output;
    output << "Scarlet " << -27 << ' ' << std::fixed << std::setprecision(2) << 2.5;
    CHECK(output.str()=="Scarlet -27 2.50");
    std::istringstream input("123 2.5"); input >> integer >> decimal;
    CHECK(integer==123 && decimal==2.5 && !input.fail());
    { std::ofstream f("/tmp/stream-test.txt",std::ios::binary); f << output.str(); CHECK(f.good()); }
    { std::ifstream f("/tmp/stream-test.txt",std::ios::binary); std::string line; std::getline(f,line); CHECK(line==output.str()); }
    time_t epoch=0; struct tm tm; CHECK(gmtime_r(&epoch,&tm));
    CHECK(strftime(buffer,sizeof buffer,"%c",&tm)>0 && std::string(buffer)=="Thu Jan  1 00:00:00 1970");
    FILE *file = fopen("/tmp/cxx-progress.txt", "ab");
    CHECK(file);
    errno = 0;
    CHECK(isatty(fileno(file)) == 0 && errno == ENOTTY);
    errno = 0;
    CHECK(isatty(-1) == 0 && errno == EBADF);
    CHECK(fputs("CXX_NATIVE_OK string=heap vector=sort chrono=monotonic float=hex-decimal-nan-range long-double=binary128 div=signed isatty=file-invalid locale=C-thread-local iostream=read-write printf=binary128 scanf=numeric\n", file) >= 0);
    CHECK(fclose(file) == 0);
    return 0;
}
