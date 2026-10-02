// SPDX-License-Identifier: MIT
use std::{fs,process::{Command,Stdio},thread,time::{Duration,Instant}};
fn fail(message:&str)->! {println!("SCARLET_LOADER_SMOKE_FAIL {message}");loop{thread::sleep(Duration::from_secs(1));}}
fn inspect(slot:usize,x:usize) {
    let result=Command::new("/bin/fixture-tool").args(["inspect",&format!("/games/fixture/Save{slot:02}.lsd"),&x.to_string(),"5"]).output().unwrap();
    print!("{}",String::from_utf8_lossy(&result.stdout));
    if !result.status.success(){fail(&format!("Save{slot:02} invalid"));}
    let bytes=fs::read(format!("/games/fixture/Save{slot:02}.lsd")).unwrap();
    print!("FIXTURE_SAVE_HEX slot={slot} ");for b in bytes{print!("{b:02x}");}println!();
}
fn main(){
    fs::create_dir_all("/tmp/player-home").unwrap();
    let generated=Command::new("/bin/fixture-tool").args(["make","/games/fixture"]).output().unwrap();
    println!("FIXTURE_GENERATOR status={:?} stdout={} stderr={}",generated.status,String::from_utf8_lossy(&generated.stdout),String::from_utf8_lossy(&generated.stderr));
    if !generated.status.success(){fail("fixture generation");}
    for name in ["RPG_RT.ldb","RPG_RT.lmt","Map0001.lmu"] {
        let bytes=fs::read(format!("/games/fixture/{name}")).unwrap_or_else(|_|fail("fixture file missing"));
        println!("FIXTURE_INPUT {name} bytes={} header={:?}",bytes.len(),&bytes[..bytes.len().min(16)]);
        if bytes.len()<12{fail("fixture file empty");}
    }
    let mut server=Command::new("/bin/sws").env("SWS_BACKEND","cpu").spawn().unwrap();
    let deadline=Instant::now()+Duration::from_secs(15);
    while !std::path::Path::new("/tmp/sws.sock").exists(){
        if server.try_wait().unwrap().is_some()||Instant::now()>deadline{fail("SWS startup");}
        thread::sleep(Duration::from_millis(20));
    }
    thread::sleep(Duration::from_secs(6));
    for session in 1..=2 {
        if session==2 {inspect(1,7);println!("GAME_PLAYER_RESTARTING");thread::sleep(Duration::from_secs(2));}
        let output=fs::File::create(format!("/tmp/game-player-{session}.txt")).unwrap();
        let mut player=Command::new("/bin/easyrpg-player")
            .args(["--project-path","/games/fixture","--save-path","/games/fixture","--window","--no-audio","--no-rtp","--no-vsync","--no-log-color","--seed","1"])
            .env("SDL_VIDEODRIVER","scarlet").env("SDL_RENDER_DRIVER","software")
            .env("HOME","/tmp/player-home").env("LANG","C").current_dir("/games/fixture")
            .stdout(Stdio::from(output.try_clone().unwrap())).stderr(Stdio::from(output)).spawn().unwrap();
        println!("GAME_PLAYER_LAUNCHED session={session} pid={}",player.id());
        let mut previous=String::new();
        loop {
            let log=fs::read_to_string(format!("/tmp/game-player-{session}.txt")).unwrap_or_default();
            if log.starts_with(&previous)&&log.len()>previous.len(){print!("{}",&log[previous.len()..]);previous=log;}
            if let Some(status)=player.try_wait().unwrap(){
                if !status.success(){fail(&format!("Player session={session} {status:?}"));}
                println!("GAME_PLAYER_EXIT_OK session={session} code=0");break;
            }
            thread::sleep(Duration::from_millis(20));
        }
    }
    inspect(2,8);
    println!("GAME_SAVE_RESTART_LOAD_OK");println!("SCARLET_LOADER_SMOKE_OK");
    loop{thread::sleep(Duration::from_secs(1));}
}
