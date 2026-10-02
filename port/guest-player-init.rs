use std::{fs, process::{Command,Stdio}, thread, time::{Duration,Instant}};
fn fail(message: &str) -> ! {
    println!("SCARLET_LOADER_SMOKE_FAIL {message}");
    loop { thread::sleep(Duration::from_secs(1)); }
}
fn main() {
    fs::create_dir_all("/games").unwrap();
    fs::create_dir_all("/tmp/player-home").unwrap();
    let version_log=fs::File::create("/tmp/player-version.txt").unwrap();
    let status=Command::new("/bin/easyrpg-player").arg("--version")
        .env("HOME","/tmp/player-home").env("LANG","C").current_dir("/games")
        .stdout(Stdio::from(version_log.try_clone().unwrap())).stderr(Stdio::from(version_log))
        .status().unwrap();
    let version=fs::read_to_string("/tmp/player-version.txt").unwrap_or_default();
    print!("PLAYER_VERSION {version}");
    if !status.success() || !version.contains("0.8.1") { fail("Player --version failed"); }
    println!("PLAYER_NATIVE_CLI_OK code=0");
    let mut server=Command::new("/bin/sws").env("SWS_BACKEND","cpu").spawn().unwrap();
    let deadline=Instant::now()+Duration::from_secs(15);
    while !std::path::Path::new("/tmp/sws.sock").exists() {
        if server.try_wait().unwrap().is_some() { fail("SWS exited"); }
        if Instant::now()>deadline { fail("SWS timeout"); }
        thread::sleep(Duration::from_millis(20));
    }
    thread::sleep(Duration::from_secs(6)); // ready-notify retry without stemd
    let output=fs::File::create("/tmp/player-output.txt").unwrap();
    let mut player=Command::new("/bin/easyrpg-player")
        .args(["--window","--no-audio","--no-rtp","--no-vsync","--no-log-color","--seed","1"])
        .env("SDL_VIDEODRIVER","scarlet").env("SDL_RENDER_DRIVER","software")
        .env("HOME","/tmp/player-home").env("LANG","C").current_dir("/games")
        .stdout(Stdio::from(output.try_clone().unwrap())).stderr(Stdio::from(output))
        .spawn().unwrap();
    println!("PLAYER_NATIVE_LAUNCHED");
    let mut last=String::new();
    loop {
        let log=fs::read_to_string("/tmp/player-output.txt").unwrap_or_default();
        if log.starts_with(&last) && log.len()>last.len() { print!("{}",&log[last.len()..]);last=log; }
        if let Some(status)=player.try_wait().unwrap() {
            if !status.success() { fail(&format!("Player exited {status:?}")); }
            println!("PLAYER_NATIVE_GUEST_EXIT_OK code=0");
            println!("SCARLET_LOADER_SMOKE_OK");
            break;
        }
        thread::sleep(Duration::from_millis(20));
    }
    loop { thread::sleep(Duration::from_secs(1)); }
}
