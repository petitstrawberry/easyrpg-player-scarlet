#define SDL_MAIN_HANDLED
#include <SDL.h>
#include <SDL_scarlet.h>
#include <sws_client.h>
#include <stdio.h>
#include <string.h>

static void report(const char *text) {
    FILE *file = fopen("/tmp/sdl-sws-progress.txt", "ab");
    if (file) {
        if (strstr(text, "FAIL")) fprintf(file, "%s SDL=%s\n", text, SDL_GetError());
        else fprintf(file, "%s\n", text);
        fclose(file);
    }
}
#define CHECK(x) do { if (!(x)) { char text[80]; SDL_snprintf(text, sizeof(text), "SDL_SWS_FAIL line=%d", __LINE__); report(text); return __LINE__; } } while(0)

static int paint(SDL_Renderer *renderer) {
    SDL_SetRenderDrawColor(renderer, 24, 32, 48, 255);
    if (SDL_RenderClear(renderer) < 0) return -1;
    for (int i = 0; i < 3; ++i) {
        SDL_Rect rect = { 16 + i * 96, 20, 80, 160 };
        SDL_SetRenderDrawColor(renderer, i == 0 ? 240 : 32, i == 1 ? 220 : 32, i == 2 ? 240 : 32, 255);
        if (SDL_RenderFillRect(renderer, &rect) < 0) return -1;
    }
    SDL_RenderPresent(renderer);
    return 0;
}
extern "C" int main() {
    unsigned char tiny[4] = {};
    CHECK(sws_window_present(0, nullptr, 4, 1, 1, 4) == -1);
    CHECK(sws_window_present(0, tiny, 4, 2, 1, 4) == -1);
    CHECK(sws_window_present(0, tiny, 4, 1, 2, (size_t)-1) == -1);
    CHECK(SDL_SetHint(SDL_HINT_VIDEODRIVER, "scarlet") == SDL_TRUE);
    CHECK(SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER) == 0);
    CHECK(strcmp(SDL_GetCurrentVideoDriver(), "scarlet") == 0);
    SDL_Window *window = SDL_CreateWindow("Native SDL2 on Scarlet", SDL_WINDOWPOS_CENTERED,
        SDL_WINDOWPOS_CENTERED, 320, 240, SDL_WINDOW_RESIZABLE);
    CHECK(window);
    CHECK(SDL_ScarletAttachGpuImage(nullptr, 0, 0, 320, 240) == -1);
    CHECK(SDL_ScarletAttachGpuImage(window, 0, -1, 320, 240) == -1);
    CHECK(SDL_ScarletAttachGpuImage(window, 0, 0, 320, 240) == -1);
    CHECK(strstr(SDL_GetError(), "no SGFX") != nullptr); /* CPU compositor */
    CHECK(SDL_ScarletPresentGpuImage(window, 0) == -1);
    CHECK(SDL_ScarletWaitGpuRelease(window, 0, 0) == -1);
    CHECK(SDL_ScarletDetachGpuImage(window, 0) == 0);
    report("SDL_GPU_CPU_REJECTION_OK software_available=1");
    SDL_Renderer *renderer = SDL_CreateRenderer(window, -1, SDL_RENDERER_SOFTWARE);
    CHECK(renderer);
    CHECK(paint(renderer) == 0);
    SDL_SetWindowTitle(window, "Scarlet native SDL2 — software renderer");
    SDL_HideWindow(window);
    SDL_Delay(20);
    SDL_ShowWindow(window);
    SDL_RaiseWindow(window);
    SDL_Delay(20);
    SDL_PumpEvents();
    SDL_SetWindowSize(window, 352, 256);
    SDL_PumpEvents();
    int width, height;
    SDL_GetWindowSize(window, &width, &height);
    CHECK(width == 352 && height == 256);
    CHECK(paint(renderer) == 0);
    SDL_DisplayMode desktop;
    CHECK(SDL_GetDesktopDisplayMode(0, &desktop) == 0);
    CHECK(SDL_SetWindowFullscreen(window, SDL_WINDOW_FULLSCREEN_DESKTOP) == 0);
    SDL_PumpEvents();
    SDL_GetWindowSize(window, &width, &height);
    CHECK(width == desktop.w && height == desktop.h);
    CHECK(paint(renderer) == 0);
    CHECK(SDL_SetWindowFullscreen(window, 0) == 0);
    SDL_PumpEvents();
    SDL_GetWindowSize(window, &width, &height);
    CHECK(width == 352 && height == 256);
    CHECK(paint(renderer) == 0);
    SDL_Window *second = SDL_CreateWindow("SDL2 lifecycle check", 0, 0, 80, 64, 0);
    CHECK(second);
    SDL_Surface *second_surface = SDL_GetWindowSurface(second);
    CHECK(second_surface);
    SDL_FillRect(second_surface, nullptr, SDL_MapRGB(second_surface->format, 80, 40, 160));
    CHECK(SDL_UpdateWindowSurface(second) == 0);
    SDL_DestroyWindow(second);
    SDL_Delay(50);
    SDL_PumpEvents();
    CHECK(paint(renderer) == 0);
    report("SDL_SWS_READY native=1 driver=scarlet software=1 resize=352x256 fullscreen=roundtrip lifecycle=ok");
    bool key_down = false, key_up = false, click = false, motion = false;
    Uint64 deadline = SDL_GetTicks64() + 60000;
    while (SDL_GetTicks64() < deadline) {
        SDL_Event event;
        while (SDL_PollEvent(&event)) {
            if (event.type == SDL_KEYDOWN && event.key.keysym.sym == SDLK_a) key_down = true;
            if (event.type == SDL_KEYUP && event.key.keysym.sym == SDLK_a) key_up = true;
            if (event.type == SDL_MOUSEBUTTONDOWN && event.button.button == SDL_BUTTON_LEFT) click = true;
            if (event.type == SDL_MOUSEMOTION) motion = true;
            if (event.type == SDL_WINDOWEVENT && event.window.event == SDL_WINDOWEVENT_CLOSE) {
                report("SDL_SWS_FAIL unexpected close"); return 1;
            }
        }
        if (key_down && key_up && click && motion) {
            report("SDL_SWS_INPUT_OK a-down=1 a-up=1 mouse-click=1 mouse-motion=1");
            SDL_DestroyRenderer(renderer);
            SDL_DestroyWindow(window);
            SDL_Quit();
            report("SDL_SWS_EXIT_OK");
            return 0;
        }
        SDL_Delay(5);
    }
    report("SDL_SWS_FAIL input timeout");
    return 1;
}
