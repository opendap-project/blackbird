//! `boot cover`, run by the composer's unit when the composer stops: puts the boot UI on the display
//! until the next composer, unless one is already there or the system is shutting down. Before the
//! composer is asked to stop (ExecStop), it waits until the boot UI is armed, so the composer can hand
//! the display over without a blank frame; after a crash (ExecStopPost), the boot UI simply takes the
//! free display.

use std::time::Duration;

use crate::handoff::{Host, RunDir};

/// The longest a stopping composer's unit waits for the boot UI to be ready to cover it.
pub const COVER_TIMEOUT: Duration = Duration::from_secs(1);

pub fn cover(run: &RunDir, host: &impl Host) -> i32 {
    // A boot UI still holding the display (not yet handed over) covers it already.
    if host.stopping() || (run.boot_ui_running(host) && !run.released.exists()) {
        return 0;
    }
    if !host.start_cover() {
        crate::log("cannot start the boot UI to cover the composer");
        return 0;
    }
    if !host.wait_for(&run.armed, COVER_TIMEOUT) {
        crate::log("the boot UI was not ready in time to cover the composer");
    }
    0
}

#[cfg(test)]
mod tests {
    use std::fs;

    use super::*;
    use crate::handoff::fake::{self, run_dir};

    #[test]
    fn never_while_the_system_shuts_down() {
        let run = run_dir("cover-stopping");
        let host = fake::Host {
            stopping: true,
            can_start: true,
            ..Default::default()
        };
        assert_eq!(cover(&run, &host), 0);
        assert_eq!(*host.started.borrow(), 0);
    }

    #[test]
    fn a_boot_ui_still_holding_the_display_covers_already() {
        let run = run_dir("cover-holding");
        fs::write(&run.pid, "9\n").unwrap();
        let mut host = fake::Host {
            can_start: true,
            ..Default::default()
        };
        host.alive.insert(9);
        cover(&run, &host);
        assert_eq!(*host.started.borrow(), 0);
        // Once it has handed the display over, a new one covers the restart.
        run.release();
        cover(&run, &host);
        assert_eq!(*host.started.borrow(), 1);
    }

    #[test]
    fn starts_the_cover_and_waits_until_it_is_armed() {
        let run = run_dir("cover-arms");
        let mut host = fake::Host {
            can_start: true,
            ..Default::default()
        };
        host.appears.insert(run.armed.clone());
        cover(&run, &host);
        assert_eq!(
            *host.waits.borrow(),
            vec![(run.armed.clone(), COVER_TIMEOUT)]
        );
        assert_eq!(*host.clock.borrow(), Duration::ZERO);
    }

    #[test]
    fn a_cover_that_never_arms_costs_the_timeout_only() {
        let run = run_dir("cover-late");
        let host = fake::Host {
            can_start: true,
            ..Default::default()
        };
        cover(&run, &host);
        assert_eq!(*host.clock.borrow(), COVER_TIMEOUT);
    }

    #[test]
    fn a_unit_that_does_not_start_is_not_waited_for() {
        let run = run_dir("cover-fails");
        let host = fake::Host::default();
        cover(&run, &host);
        assert_eq!(*host.started.borrow(), 1);
        assert!(host.waits.borrow().is_empty());
    }
}
