//! `boot`: the boot UI's command line (the boot UI itself is the library).

use blackbird_platform::cli::{Error, Spec};
use blackbird_platform::run;

#[cfg(target_os = "linux")]
use blackbird_apps_boot::{cover, handoff, linux};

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
        Some("handoff") => handoff::handoff(&handoff::RunDir::system(), &linux::System),
        Some(_) => cover::cover(&handoff::RunDir::system(), &linux::System),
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
