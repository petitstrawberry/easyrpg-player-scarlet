// Bounded native C++ startup probe, NOT the EasyRPG interpreter.
// Uses the unmodified upstream bitmap-font glyph header, Scarlet C headers,
// the Scarlet CRT and the Rust std-backed native libc. No C++ standard runtime.
#include "bitmapfont_glyph.h"
#include <stdio.h>
#include <stdlib.h>
#include <errno.h>
#include <time.h>
#include <pthread.h>
#include <string.h>

static int constructor_ran;
__attribute__((constructor)) static void before_main() {
    constructor_ran = (errno == 0);
}

static void* check_thread(void* input) {
    errno = ERANGE;
    return input;
}

#define REQUIRE(condition) do { if (!(condition)) { \
    printf("EASYRPG_NATIVE_PROBE_FAIL line=%d errno=%d\n", __LINE__, errno); \
    return 1; } } while (0)

extern "C" int main(int argc, char** argv) {
    REQUIRE(constructor_ran && argc >= 1 && argv && argv[0]);
    if (argc == 2 && strcmp(argv[1], "--exit-check") == 0) _Exit(37);
    REQUIRE(BITMAPFONT_REPLACEMENT_GLYPH.code == 65533);
    REQUIRE(BITMAPFONT_REPLACEMENT_GLYPH < 65534u);
    timespec now{};
    REQUIRE(clock_gettime(CLOCK_MONOTONIC, &now) == 0);
    auto* rgb = static_cast<unsigned char*>(malloc(12 * 12 * 3));
    REQUIRE(rgb);
    unsigned int lit = 0;
    for (unsigned int y = 0; y < 12; ++y) {
        for (unsigned int x = 0; x < 12; ++x) {
            bool on = (BITMAPFONT_REPLACEMENT_GLYPH.data[y] & (1u << (11 - x))) != 0;
            lit += on;
            unsigned int offset = (y * 12 + x) * 3;
            rgb[offset] = on ? 240 : 32;
            rgb[offset + 1] = on ? 128 : 24;
            rgb[offset + 2] = on ? 128 : 40;
        }
    }
    REQUIRE(lit == 76);
    FILE* image = fopen("/tmp/easyrpg-native-glyph.ppm", "wb");
    REQUIRE(image);
    REQUIRE(fprintf(image, "P6\n12 12\n255\n") == 13);
    REQUIRE(fwrite(rgb, 1, 12 * 12 * 3, image) == 12 * 12 * 3);
    REQUIRE(fclose(image) == 0);
    free(rgb);
    int token = 17;
    pthread_t thread;
    errno = 0;
    REQUIRE(pthread_create(&thread, nullptr, check_thread, &token) == 0);
    void* result = nullptr;
    REQUIRE(pthread_join(thread, &result) == 0 && result == &token && errno == 0);
    printf("EASYRPG_NATIVE_PROBE_OK glyph=%u lit=%u argc=%d mono_sec=%lld\n",
        BITMAPFONT_REPLACEMENT_GLYPH.code, lit, argc, static_cast<long long>(now.tv_sec));
    return 0;
}
