// Uses the existing native Vulkan cube module unmodified; exercises the SDL2
// interop separately from SDL_WINDOW_VULKAN/KHR_surface (not implemented).
mod vulkan_cube;
use std::{ffi::{c_char, c_void, CStr}, io::Write, time::Duration};
unsafe extern "C" {
    fn SDL_Init(flags: u32) -> i32;
    fn SDL_CreateWindow(title: *const c_char, x: i32, y: i32, w: i32, h: i32, flags: u32) -> *mut c_void;
    fn SDL_GetError() -> *const c_char;
    fn SDL_DestroyWindow(window: *mut c_void);
    fn SDL_Quit();
    fn SDL_ScarletAttachGpuImage(window: *mut c_void, slot: u32, handle: i32, w: u32, h: u32) -> i32;
    fn SDL_ScarletPresentGpuImage(window: *mut c_void, slot: u32) -> i32;
    fn SDL_ScarletWaitGpuRelease(window: *mut c_void, slot: u32, ms: u32) -> i32;
    fn SDL_ScarletDetachGpuImage(window: *mut c_void, slot: u32) -> i32;
    fn SDL_ScarletRetireGpuImages(window: *mut c_void, ms: u32) -> i32;
    fn SDL_CreateRenderer(window: *mut c_void, index: i32, flags: u32) -> *mut c_void;
    fn SDL_SetRenderDrawColor(renderer: *mut c_void, r: u8, g: u8, b: u8, a: u8) -> i32;
    fn SDL_RenderClear(renderer: *mut c_void) -> i32;
    fn SDL_RenderPresent(renderer: *mut c_void);
    fn SDL_DestroyRenderer(renderer: *mut c_void);
}
fn report(text: &str) {
    println!("{text}");
    let mut file = std::fs::OpenOptions::new().create(true).append(true)
        .open("/tmp/sdl-gpu-progress.txt").unwrap();
    writeln!(file, "{text}").unwrap();
}
unsafe fn check(value: i32) {
    assert_eq!(value, 0, "SDL: {}", unsafe { CStr::from_ptr(SDL_GetError()).to_string_lossy() });
}
fn main() {
    unsafe {
        check(SDL_Init(0x21)); // video + timer
        let window = SDL_CreateWindow(c"Native SDL2 Vulkan SGFX".as_ptr(), 64, 64, 512, 512, 0);
        assert!(!window.is_null(), "SDL window: {}", CStr::from_ptr(SDL_GetError()).to_string_lossy());
        let (mut cube, handle) = vulkan_cube::VulkanCube::new().unwrap();
        let (mut second, second_handle) = vulkan_cube::VulkanCube::new().unwrap();
        check(SDL_ScarletAttachGpuImage(window, 0, handle, 512, 512));
        check(SDL_ScarletAttachGpuImage(window, 1, second_handle, 512, 512));
        // Registration duplicates a borrowed object capability. Keep the
        // Vulkan resources alive, close only the separately exported handle.
        let status = scarlet_sys::syscall1(scarlet_sys::Syscall::HandleClose, handle as usize);
        assert_ne!(status, usize::MAX);
        assert_ne!(scarlet_sys::syscall1(scarlet_sys::Syscall::HandleClose, second_handle as usize), usize::MAX);
        cube.render(0.3).unwrap();
        cube.verify_readback().unwrap();
        check(SDL_ScarletPresentGpuImage(window, 0));
        assert_eq!(SDL_ScarletPresentGpuImage(window, 0), -1);
        assert_eq!(SDL_ScarletWaitGpuRelease(window, 0, 0), -1); // retained until replacement
        second.render(1.0).unwrap();
        check(SDL_ScarletPresentGpuImage(window, 1));
        check(SDL_ScarletWaitGpuRelease(window, 0, 5000));
        report("SDL_GPU_RELEASE_OK");
        cube.render(1.5).unwrap();
        check(SDL_ScarletPresentGpuImage(window, 0));
        check(SDL_ScarletWaitGpuRelease(window, 1, 5000));
        report("SDL_GPU_RELEASE_OK");
        report("SDL_GPU_READY frames=3 vulkan=1 sgfx=1 native=1");
        std::thread::sleep(Duration::from_secs(3));
        check(SDL_ScarletDetachGpuImage(window, 1));
        check(SDL_ScarletRetireGpuImages(window, 5000));
        report("SDL_GPU_RETIRE_CONFIRMED");
        SDL_DestroyWindow(window); // retires retained slot 0 in SWS
        drop(second);
        drop(cube);
        let window = SDL_CreateWindow(c"Native SDL2 software restored".as_ptr(), 64, 64, 512, 512, 0);
        assert!(!window.is_null());
        let renderer = SDL_CreateRenderer(window, -1, 1); // software
        assert!(!renderer.is_null());
        check(SDL_SetRenderDrawColor(renderer, 32, 220, 32, 255));
        check(SDL_RenderClear(renderer));
        SDL_RenderPresent(renderer);
        report("SDL_GPU_SOFTWARE_RESTORED");
        std::thread::sleep(Duration::from_secs(3));
        SDL_DestroyRenderer(renderer);
        SDL_DestroyWindow(window);
        SDL_Quit();
        report("SDL_GPU_EXIT_OK");
    }
}
