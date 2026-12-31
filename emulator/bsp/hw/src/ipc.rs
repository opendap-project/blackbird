//! What the host and the simulator window see: state files replaced whole under the run directory
//! (`led`, `als`, `mic`), the events FIFO (`events`, written only while a reader holds it open) and
//! the command FIFO the host writes to (`hw`); and what the board reads from the guest: the saved
//! light and whether a capture stream runs.

use std::{
    ffi::CString,
    fs,
    io::{self, Write},
    os::unix::fs::OpenOptionsExt,
    path::{Path, PathBuf},
};

/// The board's run directory.
pub const DIR: &str = "/run/blackbird/emulator";
/// Where the board's `emulator-settings` keeps the light across reboots.
pub const SETTINGS: &str = "/var/lib/blackbird/emulator/settings";
/// The most light a setting holds, in lux: the hardware schema's maximum
/// (`schemas/emulator-hardware.schema.json`, `light`), which the runner's tests compare with this.
pub const MAX_LUX: u32 = 100_000;
/// Where the kernel lists the sound cards.
pub const ASOUND: &str = "/proc/asound";

/// The run directory.
pub struct Run(pub PathBuf);

impl Run {
    pub fn system() -> Self {
        Run(DIR.into())
    }

    /// A file replaced whole, so a reader never sees half of it.
    pub fn publish(&self, name: &str, text: &str) {
        let path = self.0.join(name);
        let tmp = path.with_extension("new");
        if fs::write(&tmp, text)
            .and_then(|()| fs::rename(&tmp, &path))
            .is_err()
        {
            eprintln!("emulator-hw: cannot write {}", path.display());
        }
    }

    /// A change to whoever holds the events FIFO open; nobody reading, nothing written, no wait.
    pub fn notify(&self, line: &str) {
        if let Ok(mut f) = fs::OpenOptions::new()
            .write(true)
            .custom_flags(libc::O_NONBLOCK)
            .open(self.0.join("events"))
        {
            let _ = f.write_all(line.as_bytes());
        }
    }

    fn mkfifo(&self, name: &str, mode: libc::mode_t) -> io::Result<PathBuf> {
        let path = self.0.join(name);
        let _ = fs::remove_file(&path);
        let c = CString::new(path.to_str().expect("UTF-8")).expect("no NUL");
        // SAFETY: a valid C string.
        if unsafe { libc::mkfifo(c.as_ptr(), mode) } != 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(path)
    }

    /// Makes the events FIFO and the command FIFO, and opens the command FIFO to read, without
    /// blocking.
    pub fn fifos(&self) -> io::Result<fs::File> {
        self.mkfifo("events", 0o640)?;
        let path = self.mkfifo("hw", 0o620)?;
        // Read and write, so it never reports the end when a writer leaves.
        fs::OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(libc::O_NONBLOCK)
            .open(&path)
    }
}

/// Whether a capture stream runs, and whether there is any capture device at all, under `root` (a
/// `/proc/asound` tree).
pub fn microphone(root: &Path) -> (bool, bool) {
    let mut any = false;
    for card in fs::read_dir(root).into_iter().flatten().flatten() {
        if !card.file_name().to_string_lossy().starts_with("card") {
            continue;
        }
        for pcm in fs::read_dir(card.path()).into_iter().flatten().flatten() {
            if !pcm.file_name().to_string_lossy().ends_with('c') {
                continue;
            }
            any = true;
            for sub in fs::read_dir(pcm.path()).into_iter().flatten().flatten() {
                if fs::read_to_string(sub.path().join("status"))
                    .is_ok_and(|t| t.contains("RUNNING"))
                {
                    return (true, true);
                }
            }
        }
    }
    (false, any)
}

/// The light the simulator last set, from the board's settings file at `path`.
pub fn saved_light(path: &Path) -> Option<u32> {
    let text = fs::read_to_string(path).ok()?;
    text.lines()
        .filter_map(|l| l.strip_prefix("light="))
        .next_back()?
        .trim()
        .parse()
        .ok()
        .filter(|l| *l <= MAX_LUX)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn dir(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("emulator-hw-{name}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(&d).unwrap();
        d
    }

    #[test]
    fn publish_replaces_the_file_whole() {
        let run = Run(dir("publish"));
        run.publish("led", "1 2 3\n");
        run.publish("led", "4 5 6\n");
        assert_eq!(fs::read_to_string(run.0.join("led")).unwrap(), "4 5 6\n");
        assert!(!run.0.join("led.new").exists());
    }

    #[test]
    fn events_reach_a_reader_and_nobody_else() {
        let run = Run(dir("fifos"));
        let mut commands = run.fifos().unwrap();
        run.notify("mic 1\n"); // no reader: dropped, no wait
        let mut events = fs::OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_NONBLOCK)
            .open(run.0.join("events"))
            .unwrap();
        run.notify("led 1 2 3\n");
        let mut got = String::new();
        io::Read::read_to_string(&mut events, &mut got).ok();
        assert_eq!(got, "led 1 2 3\n");
        let mut buf = [0u8; 16];
        let e = io::Read::read(&mut commands, &mut buf).unwrap_err();
        assert_eq!(
            e.kind(),
            io::ErrorKind::WouldBlock,
            "nothing to read, no block"
        );
    }

    #[test]
    fn the_microphone_is_live_while_a_capture_stream_runs() {
        let root = dir("asound");
        assert_eq!(microphone(&root), (false, false));
        let sub = root.join("card0/pcm0p/sub0");
        fs::create_dir_all(&sub).unwrap();
        fs::write(sub.join("status"), "state: RUNNING\n").unwrap();
        assert_eq!(microphone(&root), (false, false), "playback is not capture");
        let sub = root.join("card0/pcm0c/sub0");
        fs::create_dir_all(&sub).unwrap();
        fs::write(sub.join("status"), "closed\n").unwrap();
        assert_eq!(microphone(&root), (false, true));
        fs::write(sub.join("status"), "state: RUNNING\n").unwrap();
        assert_eq!(microphone(&root), (true, true));
    }

    #[test]
    fn the_saved_light_is_the_last_valid_line() {
        let d = dir("settings");
        let p = d.join("settings");
        assert_eq!(saved_light(&p), None);
        fs::write(&p, "battery=50\nlight=300\nlight= 450 \n").unwrap();
        assert_eq!(saved_light(&p), Some(450));
        fs::write(&p, "light=100001\n").unwrap();
        assert_eq!(saved_light(&p), None, "above the range");
    }
}
