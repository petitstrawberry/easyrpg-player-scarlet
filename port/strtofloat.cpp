// Native ABI adapters to LLVM's existing decimal/hexadecimal parser, including
// the real binary128 long-double type. LLVM headers retain their own license.
#include <errno.h>
#include "src/__support/str_to_float.h"
template<class T> static T parse(const char *text, char **end) {
    auto result = scarlet_float::internal::strtofloatingpoint<T>(text);
    if (result.has_error()) errno = result.error;
    if (end) *end = const_cast<char *>(text + result.parsed_len);
    return result.value;
}
extern "C" float strtof(const char *text, char **end) { return parse<float>(text, end); }
extern "C" double strtod(const char *text, char **end) { return parse<double>(text, end); }
extern "C" long double strtold(const char *text, char **end) { return parse<long double>(text, end); }
extern "C" double atof(const char *text) { return strtod(text, nullptr); }
