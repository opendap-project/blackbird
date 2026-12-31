//! `blackbird-apps-boot`: the boot UI of Blackbird OS (composer and UI runtime spec §9). It owns the screen from
//! the first moment DRM is up until the composer takes over, so nothing but the intended screens is
//! ever seen while the OS loads (OS-035).
//!
//! Today it shows the splash screen. The same program is where the boot-mode menu, progress of
//! updates that need a reboot, file-system checks and "battery too low to start" belong, drawn
//! with the software renderer and no compositor, as the spec's recovery UI.
//!
//! Hand-over, run by the composer's unit just before the composer starts: `blackbird-apps-boot handoff` asks the
//! boot UI to let the display go and waits until it has (or until it is clear no boot UI runs).
//! The boot UI releases DRM master but keeps its framebuffer on screen, so the composer, whose first
//! frames show the same splash screen, takes the display without a blank frame.
//!
//! The same boot UI covers a restart of the composer, without a second minimum. `blackbird-apps-boot cover`, run
//! by the composer's unit before the composer is asked to stop, starts it and waits until it is armed:
//! the display device open, the splash screen ready, waiting for DRM master. The composer then drops
//! master with its last frame still on the display, waits until the splash screen replaces it, and
//! exits, so no blank frame shows. After a crash, the same command lets the boot UI take the
//! display the crashed composer left.

use blackbird_platform::cli::{Error, Spec};
use blackbird_platform::run;

#[cfg(target_os = "linux")]
mod linux;

const CLI: Spec = Spec {
    name: "boot",
    summary: "the boot UI: the splash screen from DRM up until the composer takes the display",
    usage: "usage: boot [--dry-run] [handoff | cover]\n\n  (none)    show the splash screen and hold the display until the composer asks for it\n  handoff   ask a running boot UI to let the display go, and wait until it has\n  cover     start the boot UI over a running composer and wait until it is armed",
    dry_run: true,
    json: false,
    flags: &[],
};

fn main() {
    let args = CLI.args();
    let command = match args.rest.as_slice() {
        [] => None,
        [c] if c == "handoff" || c == "cover" => Some(c.as_str()),
        [other, ..] => CLI.exit(
            &Error::usage(CLI.name, format!("unknown command {other}")),
            false,
        ),
    };
    if args.dry_run {
        CLI.dry_run(&match command {
            None => vec![
                "open the display device (/dev/dri/card*) and show the splash screen".into(),
                format!("write its state under {}", run::BOOT_DIR),
            ],
            Some("handoff") => vec![format!(
                "write {} and wait for {}",
                run::BOOT_HANDOFF,
                run::BOOT_RELEASED
            )],
            Some(_) => vec![format!(
                "start the boot UI and wait until it is armed ({})",
                run::BOOT_DIR
            )],
        });
    }
    #[cfg(target_os = "linux")]
    std::process::exit(match command {
        None => linux::main(),
        Some("handoff") => linux::handoff(),
        Some(_) => linux::cover(),
    });
    #[cfg(not(target_os = "linux"))]
    CLI.exit(
        &Error::new(
            "platform.unsupported",
            "the boot UI drives DRM/KMS and runs on Linux only",
            "run it on a Blackbird OS device or the virtual T1",
            "opendap deploy",
        ),
        false,
    );
}
