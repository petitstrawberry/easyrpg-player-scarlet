// Consumer checks for the minimal native SDL2 and inih build (dummy display).
#define SDL_MAIN_HANDLED
#include <SDL.h>
#include <ini.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(value) do { if (!(value)) { \
    FILE *error = fopen("/tmp/easyrpg-native-deps-error.txt", "wb"); \
    if (error) { fprintf(error, "line=%d SDL=%s errno=%d\n", __LINE__, SDL_GetError(), errno); fclose(error); } \
    return __LINE__; } } while (0)
#include <errno.h>

static int ini_value;
static int handler(void *, const char *section, const char *name, const char *value) {
    if (strcmp(section, "Game") == 0 && strcmp(name, "Width") == 0) {
        ini_value = atoi(value);
        return 1;
    }
    return 0;
}
static int thread_main(void *data) {
    SDL_Delay(3);
    return *static_cast<int *>(data);
}
static Uint32 timer_callback(Uint32 interval, void *data) {
    (void)interval;
    SDL_SemPost(static_cast<SDL_sem *>(data));
    return 0;
}
extern "C" int main() {
    CHECK(ini_parse_string("[Game]\nWidth=320\n", handler, nullptr) == 0);
    CHECK(ini_value == 320);
    CHECK(SDL_Init(SDL_INIT_TIMER) == 0);
    CHECK(SDL_SetHint(SDL_HINT_VIDEODRIVER, "dummy") == SDL_TRUE);
    CHECK(SDL_VideoInit("dummy") == 0);
    CHECK(strcmp(SDL_GetCurrentVideoDriver(), "dummy") == 0);
    SDL_Surface *surface = SDL_CreateRGBSurfaceWithFormat(0, 16, 16, 32, SDL_PIXELFORMAT_ARGB8888);
    CHECK(surface);
    SDL_Renderer *renderer = SDL_CreateSoftwareRenderer(surface);
    CHECK(renderer);
    CHECK(SDL_SetRenderDrawColor(renderer, 64, 128, 192, 255) == 0);
    CHECK(SDL_RenderClear(renderer) == 0);
    Uint32 pixel;
    SDL_memcpy(&pixel, surface->pixels, sizeof(pixel));
    Uint8 red, green, blue;
    SDL_GetRGB(pixel, surface->format, &red, &green, &blue);
    CHECK(red == 64 && green == 128 && blue == 192);
    int expected = 37, status = -1;
    Uint64 before = SDL_GetPerformanceCounter();
    SDL_Thread *thread = SDL_CreateThreadWithStackSize(thread_main, "native-sdl-probe", 8193, &expected);
    CHECK(thread);
    SDL_WaitThread(thread, &status);
    CHECK(status == 37 && SDL_GetPerformanceCounter() >= before + 1000);
    CHECK(SDL_GetPerformanceFrequency() == 1000000);
    SDL_sem *semaphore = SDL_CreateSemaphore(0);
    CHECK(semaphore);
    CHECK(SDL_AddTimer(5, timer_callback, semaphore) != 0);
    CHECK(SDL_SemWaitTimeout(semaphore, 500) == 0);
    SDL_DestroySemaphore(semaphore);
    SDL_mutex *mutex = SDL_CreateMutex();
    CHECK(mutex && SDL_LockMutex(mutex) == 0 && SDL_LockMutex(mutex) == 0);
    CHECK(SDL_UnlockMutex(mutex) == 0 && SDL_UnlockMutex(mutex) == 0);
    SDL_DestroyMutex(mutex);
    SDL_DestroyRenderer(renderer);
    SDL_FreeSurface(surface);
    SDL_Quit();
    FILE *result = fopen("/tmp/easyrpg-native-deps.txt", "wb");
    CHECK(result);
    CHECK(fputs("SDL2 dummy software-render=64,128,192 thread=37 timer=1000000 inih=320\n", result) >= 0);
    CHECK(fclose(result) == 0);
    return 0;
}
