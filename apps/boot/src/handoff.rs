//! The boot UI's state in the run directory and the hand-over of the display to the composer.
//!
//! The boot UI and the composer's unit talk through files in the boot directory
//! (`blackbird_platform::run::BOOT_*`): the boot UI marks itself armed, then on screen with its process
//! id; `boot handoff` asks for the display and waits until the boot UI has released it. Everything that
//! waits or asks the system goes through [`Host`], so the protocol runs against a fake run directory and
//! a fake clock in tests.

use std::{
    fs,
    path::{Path, PathBuf},
    time::Duration,
};

use blackbird_platform::run;

/// The longest a hand-over waits for the release.
pub const HANDOFF_TIMEOUT: Duration = Duration::from_secs(2);

/// What the protocol needs from the system: waiting for a file, whether a process lives, whether the
/// system is shutting down, and starting the unit that covers a composer restart.
pub trait Host {
    /// Waits until `path` exists, or until `timeout` passes; whether it exists.
    fn wait_for(&self, path: &Path, timeout: Duration) -> bool;
    /// Whether the process `pid` is alive.
    fn alive(&self, pid: u32) -> bool;
    /// Whether the system is shutting down.
    fn stopping(&self) -> bool;
    /// Starts the boot UI unit that covers a composer restart, without waiting for it; whether it was
    /// asked.
    fn start_cover(&self) -> bool;
}

/// The boot directory and its files.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RunDir {
    pub dir: PathBuf,
    /// `boot handoff` creates it to ask for the display...
    pub handoff: PathBuf,
    /// ...and the boot UI creates this one once it has released it.
    pub released: PathBuf,
    /// The running boot UI's process id, so a hand-over knows whether to wait.
    pub pid: PathBuf,
    /// Display open, splash ready, waiting for DRM master.
    pub armed: PathBuf,
    /// The splash screen is on the display.
    pub on_screen: PathBuf,
    /// When the splash screen first showed, in CLOCK_MONOTONIC milliseconds.
    pub shown_at: PathBuf,
}

impl RunDir {
    /// The system's boot directory (`blackbird_platform::run`).
    pub fn system() -> Self {
        RunDir {
            dir: run::BOOT_DIR.into(),
            handoff: run::BOOT_HANDOFF.into(),
            released: run::BOOT_RELEASED.into(),
            pid: run::BOOT_PID.into(),
            armed: run::BOOT_ARMED.into(),
            on_screen: run::BOOT_ON_SCREEN.into(),
            shown_at: run::SPLASH_SHOWN.into(),
        }
    }

    /// The same files under another root, the system's paths relative to it (tests).
    pub fn under(root: &Path) -> Self {
        let at = |p: PathBuf| root.join(p.strip_prefix("/").unwrap_or(&p));
        let s = RunDir::system();
        RunDir {
            dir: at(s.dir),
            handoff: at(s.handoff),
            released: at(s.released),
            pid: at(s.pid),
            armed: at(s.armed),
            on_screen: at(s.on_screen),
            shown_at: at(s.shown_at),
        }
    }

    /// At start: a hand-over left from an earlier run must not release this one at once.
    pub fn clear_stale(&self) {
        for path in [&self.handoff, &self.released, &self.armed, &self.on_screen] {
            let _ = fs::remove_file(path);
        }
    }

    /// The display device is open and the splash screen ready.
    pub fn arm(&self) {
        let _ = fs::create_dir_all(&self.dir);
        let _ = fs::write(&self.armed, "");
    }

    /// The splash screen is on the display, at `now_ms`. The first showing of a boot starts the
    /// splash screen's minimum; a later one covers a composer restart, which must not wait the
    /// minimum out again: the first time stays.
    pub fn shown(&self, pid: u32, now_ms: u64) {
        let _ = fs::write(&self.pid, format!("{pid}\n"));
        let _ = fs::write(&self.on_screen, "");
        if !self.shown_at.exists() {
            let _ = fs::write(&self.shown_at, format!("{now_ms}\n"));
        }
    }

    /// The display is released.
    pub fn release(&self) {
        let _ = fs::write(&self.released, "");
    }

    /// On exit: the boot UI's own files go, unless a later boot UI (covering a composer restart)
    /// started meanwhile and wrote its own.
    pub fn leave(&self, pid: u32) {
        let mine = fs::read_to_string(&self.pid).is_ok_and(|p| p.trim() == pid.to_string());
        if mine {
            for path in [&self.pid, &self.armed, &self.on_screen] {
                let _ = fs::remove_file(path);
            }
        }
    }

    /// Whether a boot UI is running: its process id is recorded and alive.
    pub fn boot_ui_running(&self, host: &impl Host) -> bool {
        fs::read_to_string(&self.pid)
            .ok()
            .and_then(|p| p.trim().parse::<u32>().ok())
            .is_some_and(|pid| host.alive(pid))
    }
}

/// The composer side of the hand-over: ask, then wait for the release if a boot UI is running.
pub fn handoff(run: &RunDir, host: &impl Host) -> i32 {
    let _ = fs::create_dir_all(&run.dir);
    // A boot UI covering a restart may still be armed, waiting for the old composer's DRM master,
    // with no process id recorded yet: it is about to take the display, so wait for it too
    // (otherwise the new composer and the cover race for the display and the composer fails to start).
    let running = run.boot_ui_running(host) || run.armed.exists();
    if fs::write(&run.handoff, "").is_err() {
        crate::log("cannot ask for the display");
        return 0;
    }
    if running && !host.wait_for(&run.released, HANDOFF_TIMEOUT) {
        crate::log("the boot UI did not release the display in time");
    }
    0
}

#[cfg(test)]
pub(crate) mod fake {
    use std::{cell::RefCell, collections::HashSet, path::Path, path::PathBuf, time::Duration};

    /// A system whose files appear when the script says, on a clock that moves only while waiting.
    #[derive(Default)]
    pub struct Host {
        /// Files that appear while someone waits for them.
        pub appears: HashSet<PathBuf>,
        pub alive: HashSet<u32>,
        pub stopping: bool,
        pub can_start: bool,
        /// Every wait, with its timeout.
        pub waits: RefCell<Vec<(PathBuf, Duration)>>,
        pub started: RefCell<u32>,
        /// The fake clock: how long the waits took.
        pub clock: RefCell<Duration>,
    }

    impl super::Host for Host {
        fn wait_for(&self, path: &Path, timeout: Duration) -> bool {
            self.waits.borrow_mut().push((path.into(), timeout));
            if path.exists() {
                return true;
            }
            if self.appears.contains(path) {
                std::fs::write(path, "").unwrap();
                return true;
            }
            *self.clock.borrow_mut() += timeout;
            false
        }
        fn alive(&self, pid: u32) -> bool {
            self.alive.contains(&pid)
        }
        fn stopping(&self) -> bool {
            self.stopping
        }
        fn start_cover(&self) -> bool {
            *self.started.borrow_mut() += 1;
            self.can_start
        }
    }

    /// A fresh run directory under the system's temporary folder.
    pub fn run_dir(name: &str) -> super::RunDir {
        let root =
            std::env::temp_dir().join(format!("blackbird-boot-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&root);
        let run = super::RunDir::under(&root);
        std::fs::create_dir_all(&run.dir).unwrap();
        run
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use fake::run_dir;

    #[test]
    fn the_run_dir_is_the_platform_s() {
        let s = RunDir::system();
        assert_eq!(s.armed, Path::new(blackbird_ui_splash::COVER_ARMED_PATH));
        assert_eq!(
            s.on_screen,
            Path::new(blackbird_ui_splash::COVER_SHOWN_PATH)
        );
        assert_eq!(s.shown_at, Path::new(blackbird_ui_splash::SHOWN_AT_PATH));
        let t = RunDir::under(Path::new("/tmp/x"));
        assert_eq!(t.handoff, Path::new("/tmp/x/run/blackbird/boot/handoff"));
    }

    #[test]
    fn a_handoff_without_a_boot_ui_asks_and_does_not_wait() {
        let run = run_dir("no-ui");
        let host = fake::Host::default();
        assert_eq!(handoff(&run, &host), 0);
        assert!(run.handoff.exists());
        assert!(host.waits.borrow().is_empty());
    }

    #[test]
    fn a_handoff_waits_for_a_running_boot_ui_to_release() {
        let run = run_dir("running");
        fs::write(&run.pid, "42\n").unwrap();
        let mut host = fake::Host::default();
        host.alive.insert(42);
        host.appears.insert(run.released.clone());
        handoff(&run, &host);
        assert_eq!(
            *host.waits.borrow(),
            vec![(run.released.clone(), HANDOFF_TIMEOUT)]
        );
        assert_eq!(*host.clock.borrow(), Duration::ZERO, "released at once");
    }

    #[test]
    fn a_handoff_waits_for_an_armed_cover_and_gives_up_after_the_timeout() {
        let run = run_dir("armed");
        run.arm();
        let host = fake::Host::default();
        assert_eq!(handoff(&run, &host), 0);
        assert_eq!(host.waits.borrow().len(), 1);
        assert_eq!(*host.clock.borrow(), HANDOFF_TIMEOUT);
    }

    #[test]
    fn a_dead_boot_ui_s_pid_does_not_count() {
        let run = run_dir("dead");
        fs::write(&run.pid, "42\n").unwrap();
        let host = fake::Host::default();
        assert!(!run.boot_ui_running(&host));
        handoff(&run, &host);
        assert!(host.waits.borrow().is_empty());
    }

    #[test]
    fn the_boot_ui_s_files_through_a_run() {
        let run = run_dir("states");
        for p in [&run.handoff, &run.released, &run.armed, &run.on_screen] {
            fs::write(p, "").unwrap();
        }
        run.clear_stale();
        assert!(!run.handoff.exists() && !run.released.exists() && !run.armed.exists());
        run.arm();
        assert!(run.armed.exists());
        run.shown(7, 1000);
        run.shown(7, 5000);
        assert_eq!(
            fs::read_to_string(&run.shown_at).unwrap(),
            "1000\n",
            "the first time stays"
        );
        assert_eq!(fs::read_to_string(&run.pid).unwrap(), "7\n");
        run.release();
        assert!(run.released.exists());
        run.leave(7);
        assert!(!run.pid.exists() && !run.armed.exists() && !run.on_screen.exists());
        assert!(
            run.shown_at.exists(),
            "the minimum's start stays for the boot"
        );
    }

    #[test]
    fn leaving_keeps_a_later_boot_ui_s_files() {
        let run = run_dir("later");
        run.arm();
        run.shown(7, 1);
        fs::write(&run.pid, "8\n").unwrap();
        run.leave(7);
        assert!(run.pid.exists() && run.armed.exists() && run.on_screen.exists());
    }
}
