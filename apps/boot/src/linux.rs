//! The boot UI on Linux: the run of the splash screen, and the system behind the hand-over
//! (inotify, `/proc`, systemd).

use std::{path::Path, time::Duration};

use rustix::{
    event::{PollFd, PollFlags, Timespec, poll},
    fs::inotify,
    time::{ClockId, clock_gettime},
};

use crate::{
    drm::Screen,
    handoff::{Host, RunDir},
    log,
};

/// The longest the boot UI waits for the composer before it gives the display up anyway.
const WAIT_FOR_COMPOSER: Duration = Duration::from_secs(60);
/// The longest the boot UI waits for a stopping composer to let the display go.
const MASTER_TIMEOUT: Duration = Duration::from_secs(10);
/// How long the framebuffer stays after the hand-over, for the composer's first frame to replace it.
const LINGER: Duration = Duration::from_secs(10);

/// Tells systemd the boot UI is ready (sd_notify, `Type=notify`): once the splash screen is on the
/// display, or once it is clear none will be shown. The composer's unit is ordered after this one, so
/// it starts only then. Sent once, when dropped at the latest.
struct Ready(bool);

impl Ready {
    fn now(&mut self) {
        if !self.0 {
            self.0 = true;
            if let Some(path) = std::env::var_os("NOTIFY_SOCKET") {
                let sock = std::os::unix::net::UnixDatagram::unbound();
                if let Err(err) = sock.and_then(|s| s.send_to(b"READY=1", &path)) {
                    log(&format!("cannot notify systemd: {err}"));
                }
            }
        }
    }
}

impl Drop for Ready {
    fn drop(&mut self) {
        self.now();
    }
}

/// The running system.
pub struct System;

impl Host for System {
    /// Through inotify on the file's folder.
    fn wait_for(&self, path: &Path, timeout: Duration) -> bool {
        wait_for(path, timeout)
    }

    fn alive(&self, pid: u32) -> bool {
        Path::new(&format!("/proc/{pid}")).exists()
    }

    fn stopping(&self) -> bool {
        std::process::Command::new("systemctl")
            .arg("is-system-running")
            .output()
            .is_ok_and(|o| o.stdout.starts_with(b"stopping"))
    }

    fn start_cover(&self) -> bool {
        std::process::Command::new("systemctl")
            .args(["start", "--no-block", "blackbird-boot-cover.service"])
            .status()
            .is_ok_and(|s| s.success())
    }
}

fn monotonic_ms() -> u64 {
    let now = clock_gettime(ClockId::Monotonic);
    now.tv_sec as u64 * 1000 + now.tv_nsec as u64 / 1_000_000
}

/// Shows the splash screen and holds the display until the composer asks for it.
pub fn main() -> i32 {
    let run = RunDir::system();
    let mut ready = Ready(false);
    run.clear_stale();
    let screen = match Screen::prepare() {
        Ok(s) => s,
        Err(code) => return code,
    };
    run.arm();
    if !screen.take_master(MASTER_TIMEOUT) {
        log("the display stayed taken: nothing to show");
        return 0;
    }
    if let Err(err) = screen.show() {
        log(&format!("cannot show the splash screen: {err}"));
        return 1;
    }
    let pid = std::process::id();
    run.shown(pid, monotonic_ms());
    ready.now();

    System.wait_for(&run.handoff, WAIT_FOR_COMPOSER);
    screen.release();
    run.release();
    std::thread::sleep(LINGER);
    run.leave(pid);
    0
}

/// Waits until `path` appears in its folder of /run/blackbird, through inotify on that folder, or
/// until `timeout` passes.
fn wait_for(path: &Path, timeout: Duration) -> bool {
    if path.exists() {
        return true;
    }
    let Ok(fd) = inotify::init(inotify::CreateFlags::CLOEXEC) else {
        std::thread::sleep(timeout);
        return path.exists();
    };
    let dir = path
        .parent()
        .unwrap_or(Path::new(blackbird_platform::run::DIR));
    let _ = std::fs::create_dir_all(dir);
    if inotify::add_watch(
        &fd,
        dir,
        inotify::WatchFlags::CREATE | inotify::WatchFlags::MOVED_TO,
    )
    .is_err()
    {
        std::thread::sleep(timeout);
        return path.exists();
    }
    let deadline = std::time::Instant::now() + timeout;
    let mut buf = [0u8; 1024];
    while !path.exists() {
        let left = deadline.saturating_duration_since(std::time::Instant::now());
        if left.is_zero() {
            return false;
        }
        let timeout = Timespec {
            tv_sec: left.as_secs() as _,
            tv_nsec: left.subsec_nanos() as _,
        };
        let mut fds = [PollFd::new(&fd, PollFlags::IN)];
        if poll(&mut fds, Some(&timeout)).is_ok_and(|n| n > 0) {
            let _ = rustix::io::read(&fd, &mut buf);
        }
    }
    true
}
