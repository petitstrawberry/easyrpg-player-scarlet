// SPDX-License-Identifier: MIT
// Feed EasyRPG's existing mixer into the existing native SAS shared ring.
use sas_client::{SasClient, StreamConfig};
use std::{ffi::c_void, sync::{Arc, atomic::{AtomicBool, Ordering}, mpsc},
    thread::{self, JoinHandle}, time::{Duration, Instant}};

type Callback = unsafe extern "C" fn(*mut c_void, *mut u8, u32);
pub struct Audio { stop: Arc<AtomicBool>, failed: Arc<AtomicBool>, worker: Option<JoinHandle<()>> }

#[unsafe(no_mangle)]
pub extern "C" fn ep_scarlet_audio_open(callback: Callback, userdata: *mut c_void) -> *mut Audio {
    let stop = Arc::new(AtomicBool::new(false));
    let failed = Arc::new(AtomicBool::new(false));
    let (ready_tx, ready_rx) = mpsc::sync_channel(1);
    let (worker_stop, worker_failed) = (stop.clone(), failed.clone());
    let userdata = userdata as usize;
    let worker = thread::spawn(move || {
        let started = Instant::now();
        let setup = (|| {
            let mut client = SasClient::connect()?;
            let config = StreamConfig {format: 1, rate: 48000, channels: 2,
                period_frames: 480, buffer_frames: 3840};
            let stream = client.configure_cancellable(&config, ||
                worker_stop.load(Ordering::Acquire) || started.elapsed() > Duration::from_secs(3))?
                .ok_or(sas_client::Error::ReceiveFailed)?;
            Ok::<_, sas_client::Error>((client, stream))
        })();
        let (_client, mut stream) = match setup {
            Ok(value) => value,
            Err(error) => {eprintln!("SCARLET_AUDIO_OPEN_FAILED {error:?}");let _ = ready_tx.send(false);return;}
        };
        println!("SCARLET_AUDIO_OPEN backend=SAS rate=48000 channels=2 format=S16LE period=480 ring=3840");
        let _ = ready_tx.send(true);
        let mut samples = [0_i16; 960];
        let (mut nonzero, mut peak, mut next_log) = (0_u64, 0_u32, 48000_u64);
        let trace = std::env::var("EASYRPG_SCARLET_AUDIO_TRACE").as_deref() == Ok("1");
        while !worker_stop.load(Ordering::Acquire) {
            if stream.is_closed() {
                worker_failed.store(true, Ordering::Release);
                eprintln!("SCARLET_AUDIO_STREAM_FAILED closed=true");break;
            }
            if stream.writable_frames() < 480 {thread::sleep(Duration::from_millis(2));continue;}
            // C++ owner remains alive until close joins this worker. Its
            // callback locks GenericAudio for the complete mixer operation.
            unsafe {callback(userdata as *mut c_void, samples.as_mut_ptr().cast(), 1920);}
            let buffer_peak = samples.iter().map(|s|i32::from(*s).unsigned_abs()).max().unwrap_or(0);
            peak = peak.max(buffer_peak);
            if buffer_peak != 0 {nonzero += 1;}
            let bytes = unsafe {std::slice::from_raw_parts(samples.as_ptr().cast::<u8>(),1920)};
            if stream.write(bytes) != 480 {
                worker_failed.store(true, Ordering::Release);
                eprintln!("SCARLET_AUDIO_STREAM_FAILED short_write=true");break;
            }
            if trace && (stream.write_frames() >= next_log || nonzero == 1 && buffer_peak != 0) {
                println!("SCARLET_AUDIO_PCM written={} consumed={} nonzero_buffers={} peak={}",
                    stream.write_frames(),stream.read_frames(),nonzero,peak);
                next_log = stream.write_frames() + 48000;
            }
        }
        stream.begin_drain();
        let deadline = Instant::now() + Duration::from_millis(300);
        while !stream.is_empty() && !stream.is_closed() && Instant::now() < deadline {
            thread::sleep(Duration::from_millis(2));
        }
        // Dropping the control socket informs SAS, without an unbounded
        // close RPC; SasStream owns and unmaps its shared mapping.
        println!("SCARLET_AUDIO_CLOSED written={} consumed={} nonzero_buffers={} peak={} failed={}",
            stream.write_frames(),stream.read_frames(),nonzero,peak,worker_failed.load(Ordering::Acquire));
    });
    if ready_rx.recv_timeout(Duration::from_secs(4)).ok() != Some(true) {
        stop.store(true, Ordering::Release);let _ = worker.join();return std::ptr::null_mut();
    }
    Box::into_raw(Box::new(Audio {stop,failed,worker:Some(worker)}))
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn ep_scarlet_audio_failed(audio: *const Audio) -> i32 {
    unsafe {audio.as_ref()}.is_some_and(|audio|audio.failed.load(Ordering::Acquire)) as i32
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn ep_scarlet_audio_close(audio: *mut Audio) {
    if audio.is_null() {return;}
    let mut audio = unsafe {Box::from_raw(audio)};
    audio.stop.store(true, Ordering::Release);
    if let Some(worker) = audio.worker.take() {let _ = worker.join();}
}
