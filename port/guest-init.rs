// Test init for the isolated initramfs. No services, networking or host shares.
use std::process::Command;
fn main() {
    let status = Command::new("/bin/easyrpg-native-probe").status();
    match status {
        Ok(status) if status.success() => {
            let image = std::fs::read("/tmp/easyrpg-native-glyph.ppm").unwrap();
            assert_eq!(image.len(), 445);
            assert_eq!(&image[..13], b"P6\n12 12\n255\n");
            let lit = image[13..].chunks_exact(3).filter(|p| p[0] == 240).count();
            assert_eq!(lit, 76);
            println!("EASYRPG_CPP_GUEST_EXIT_OK code=0 ppm_bytes={} lit={}", image.len(), lit);
            let exit_status = Command::new("/bin/easyrpg-native-probe").arg("--exit-check").status().unwrap();
            assert_eq!(exit_status.code(), Some(37));
            println!("SCARLET_NATIVE_EXIT_OK code=37");
            let deps_status = Command::new("/bin/easyrpg-native-deps").status().unwrap();
            if !deps_status.success() {
                println!("deps error: {:?}", std::fs::read_to_string("/tmp/easyrpg-native-deps-error.txt"));
                println!("SCARLET_LOADER_SMOKE_FAIL deps={:?}", deps_status);
                loop { std::thread::sleep(std::time::Duration::from_secs(1)); }
            }
            let deps = std::fs::read_to_string("/tmp/easyrpg-native-deps.txt").unwrap();
            assert_eq!(deps, "SDL2 dummy software-render=64,128,192 thread=37 timer=1000000 inih=320\n");
            println!("EASYRPG_NATIVE_DEPS_OK {}", deps.trim());
            println!("SCARLET_LOADER_SMOKE_OK");
        }
        other => println!("SCARLET_LOADER_SMOKE_FAIL {:?}", other),
    }
    loop { std::thread::sleep(std::time::Duration::from_secs(1)); }
}
