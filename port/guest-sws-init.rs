use std::{
    fs,
    process::Command,
    thread,
    time::{Duration, Instant},
};
fn main() {
    let mut server = Command::new("/bin/sws")
        .env("SWS_BACKEND", "cpu")
        .spawn()
        .unwrap();
    let deadline = Instant::now() + Duration::from_secs(15);
    while !std::path::Path::new("/tmp/sws.sock").exists() {
        if let Some(status) = server.try_wait().unwrap() {
            println!("SCARLET_LOADER_SMOKE_FAIL sws={:?}", status);
            loop {
                thread::sleep(Duration::from_secs(1));
            }
        }
        assert!(Instant::now() < deadline, "SWS startup timeout");
        thread::sleep(Duration::from_millis(20));
    }
    // This deliberately minimal fixture has no stemd. SWS's ready-notify
    // retries take five seconds before its compositor event loop starts.
    thread::sleep(Duration::from_secs(6));
    let mut demo = Command::new("/bin/sdl2-native-sws-probe").spawn().unwrap();
    let mut last = String::new();
    loop {
        if let Ok(progress) = fs::read_to_string("/tmp/sdl-sws-progress.txt") {
            if progress != last {
                print!("{}", &progress[last.len()..]);
                last = progress;
            }
        }
        if let Some(status) = demo.try_wait().unwrap() {
            if status.success() && last.contains("SDL_SWS_EXIT_OK") {
                println!("SDL_SWS_GUEST_EXIT_OK code=0");
                println!("SCARLET_LOADER_SMOKE_OK");
            } else {
                println!("SCARLET_LOADER_SMOKE_FAIL demo={:?}", status);
            }
            break;
        }
        thread::sleep(Duration::from_millis(20));
    }
    loop {
        thread::sleep(Duration::from_secs(1));
    }
}
