use std::{fs, process::Command, thread, time::Duration};
fn main() {
    let mut server = Command::new("/bin/sws").env("SWS_BACKEND", "sgfx").spawn().unwrap();
    for _ in 0..750 {
        if std::path::Path::new("/tmp/sws.sock").exists() { break; }
        assert!(server.try_wait().unwrap().is_none(), "SWS exited");
        thread::sleep(Duration::from_millis(20));
    }
    thread::sleep(Duration::from_secs(6)); // fixture has no stemd
    let status = Command::new("/bin/sdl-gpu-probe").env("SDL_VIDEODRIVER", "scarlet").status().unwrap();
    let progress = fs::read_to_string("/tmp/sdl-gpu-progress.txt").unwrap_or_default();
    print!("{progress}");
    if status.success() && progress.contains("SDL_GPU_EXIT_OK") &&
        progress.matches("SDL_GPU_RELEASE_OK").count() == 2 && progress.contains("SDL_GPU_SOFTWARE_RESTORED") &&
        progress.contains("SDL_GPU_RETIRE_CONFIRMED") {
        println!("SCARLET_LOADER_SMOKE_OK");
    } else { println!("SCARLET_LOADER_SMOKE_FAIL gpu={status:?}"); }
    loop { thread::sleep(Duration::from_secs(1)); }
}
