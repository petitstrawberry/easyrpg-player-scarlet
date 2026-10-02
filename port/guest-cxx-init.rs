use std::{process::Command, thread, time::Duration};
fn main() {
    let status = Command::new("/bin/native-cxx-probe").status().unwrap();
    let progress = std::fs::read_to_string("/tmp/cxx-progress.txt").unwrap_or_default();
    print!("{progress}");
    if status.success() && progress.contains("CXX_NATIVE_OK") && progress.contains("CXX_FINALIZER_OK") {
        println!("CXX_GUEST_EXIT_OK code=0");
        println!("SCARLET_LOADER_SMOKE_OK");
    } else { println!("SCARLET_LOADER_SMOKE_FAIL cxx={status:?}"); }
    loop { thread::sleep(Duration::from_secs(1)); }
}
