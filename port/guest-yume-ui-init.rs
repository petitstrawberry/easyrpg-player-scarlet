// SPDX-License-Identifier: MIT
use std::{fs,process::{Command,Stdio},thread,time::{Duration,Instant}};
fn fail(message:&str)->! {println!("SCARLET_LOADER_SMOKE_FAIL {message}");loop{thread::sleep(Duration::from_secs(1));}}
fn main(){
    fs::create_dir_all("/tmp/player-home").unwrap();
    fs::create_dir_all("/tmp/yume-saves").unwrap();
    let info=Command::new("/bin/fixture-tool").args(["yume-info","/games/yume","3"]).output().unwrap();
    println!("YUME_PREFLIGHT status={:?} stdout={} stderr={}",info.status,String::from_utf8_lossy(&info.stdout),String::from_utf8_lossy(&info.stderr));
    if !info.status.success(){fail("Yume CP932/database preflight");}
    let backend=if std::path::Path::new("/etc/yume-ui-cpu").exists(){"cpu"}else{"sgfx"};
    let mut server=Command::new("/bin/sws").env("SWS_BACKEND",backend).spawn().unwrap();
    let deadline=Instant::now()+Duration::from_secs(15);
    while !std::path::Path::new("/tmp/sws.sock").exists(){
        if server.try_wait().unwrap().is_some()||Instant::now()>deadline{fail("SWS startup");}
        thread::sleep(Duration::from_millis(20));
    }
    thread::sleep(Duration::from_secs(6));
    let save_test=std::path::Path::new("/etc/yume-save-test").exists();
    for session in 1..=if save_test {2}else{1} {
        let output=fs::File::create("/tmp/yume-player.txt").unwrap();
        let mut player=Command::new("/bin/easyrpg-player")
            .args(["--project-path","/games/yume","--save-path","/tmp/yume-saves","--encoding","932","--fullscreen","--no-audio","--no-rtp","--no-vsync","--no-log-color","--seed","1"])
            .env("SCARLET_UI_BACKEND",backend)
            .env("EASYRPG_SCARLET_UI_TRACE_INPUT","1")
            .env("HOME","/tmp/player-home").env("LANG","C").current_dir("/games/yume")
            .stdout(Stdio::from(output.try_clone().unwrap())).stderr(Stdio::from(output)).spawn().unwrap();
        println!("YUME_PLAYER_LAUNCHED session={session} pid={}",player.id());
        let mut previous=String::new();
        loop {
            let log=fs::read_to_string("/tmp/yume-player.txt").unwrap_or_default();
            if log.starts_with(&previous)&&log.len()>previous.len(){print!("{}",&log[previous.len()..]);previous=log;}
            if let Some(status)=player.try_wait().unwrap(){
                if !status.success(){fail(&format!("Yume Player {status:?}"));}
                println!("YUME_PLAYER_EXIT_OK session={session} code=0");break;
            }
            thread::sleep(Duration::from_millis(20));
        }
        if save_test {
            let save=Command::new("/bin/fixture-tool").args(["yume-save","/tmp/yume-saves/Save01.lsd"]).output().unwrap();
            println!("YUME_SAVE_CHECK session={session} status={:?} stdout={} stderr={}",save.status,String::from_utf8_lossy(&save.stdout),String::from_utf8_lossy(&save.stderr));
            if !save.status.success(){fail("Yume save parse");}
            if session==1 {println!("YUME_PLAYER_RESTARTING");thread::sleep(Duration::from_secs(2));}
        }
    }
    if save_test {println!("YUME_SAVE_RESTART_LOAD_OK");}
    thread::sleep(Duration::from_millis(300)); // Let the harness release Alt/F4 before QEMU closes QMP.
    println!("SCARLET_LOADER_SMOKE_OK");loop{thread::sleep(Duration::from_secs(1));}
}
