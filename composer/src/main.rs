//! `blackbird-composer`: the Blackbird OS composer (RFC 0012): the compositor, the input pipeline and the
//! interface primitives' runtime (system ADR 0002, ADR 0012; composer and UI runtime spec). The OS
//! Shell is a separate layer on top of it, not designed yet; the parts of it this process draws
//! today (the status bar, the power menu, toasts, the display's rules) are drafts that shape the
//! primitives.
//!
//! Bring-up scope (development workflow, milestone M1):
//! - drives the display the hardware offers through DRM/KMS, with GBM and GLES, on a logind
//!   session through libseat;
//! - shows the product host full screen, and starts it (`blackbird-composer -- <command>`) until the
//!   orchestrator does;
//! - forwards touch to it;
//! - turns button codes into roles from the device description, never from key names in code.
//!
//! Not yet: system layers, places and gestures, the bus, presentation and the other protocols of
//! spec §2. Those land milestone by milestone.

#[cfg(any(target_os = "linux", test))]
mod activities;
#[cfg(target_os = "linux")]
mod linux;
// Used by the Linux composer; built on other hosts only for its tests.
#[cfg(any(target_os = "linux", test))]
mod combinations;
#[cfg(any(target_os = "linux", test))]
mod display_policy;
#[cfg(any(target_os = "linux", test))]
mod forward;
#[cfg(any(target_os = "linux", test))]
mod power;
#[cfg(any(target_os = "linux", test))]
mod power_menu;
#[cfg(any(target_os = "linux", test))]
mod restart;
#[cfg(any(target_os = "linux", test))]
mod splash_timeline;
#[cfg(any(target_os = "linux", test))]
mod status_bar;
#[cfg(any(target_os = "linux", test))]
mod tokens;
#[cfg(any(target_os = "linux", test))]
mod touch_marks;

use blackbird_platform::cli::Spec;

/// The command line (command standard §5, device binaries).
pub(crate) const CLI: Spec = Spec {
    name: "composer",
    summary: "the Blackbird OS composer: display, input and the interface primitives' runtime",
    usage: "usage: composer [--dry-run] [--description FILE] [-- COMMAND...]\n\n  --description FILE   the device description (default: the one the hardware hands over at boot)\n  -- COMMAND...        the product host to start once the display is up",
    dry_run: true,
    json: false,
    flags: &[("--description", 1)],
};

fn main() {
    #[cfg(target_os = "linux")]
    linux::main();
    #[cfg(not(target_os = "linux"))]
    {
        CLI.args();
        CLI.exit(
            &blackbird_platform::cli::Error::new(
                "platform.unsupported",
                "the composer drives DRM/KMS and runs on Linux only",
                "run blackbird-apps-player directly on this host, or the composer on the virtual T1",
                "cargo run -p blackbird-apps-player",
            ),
            false,
        );
    }
}
