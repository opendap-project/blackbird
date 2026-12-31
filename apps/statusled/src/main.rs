//! `statusled`: the status LED service's command line (the service itself is the library).

use blackbird_platform::cli::{Error, Spec};

/// The command line (command standard §5, device binaries).
const CLI: Spec = Spec {
    name: "statusled",
    summary: "the status LED: shows the highest-priority state in its IEC 60073 colour and pattern",
    usage: "usage: statusled [--dry-run]\n\nRuns as a service. Other programs request a state with a file in /run/blackbird/statusled/requests/.",
    dry_run: true,
    json: false,
    flags: &[],
};

fn main() {
    let args = CLI.args();
    if let Some(extra) = args.rest.first() {
        CLI.exit(
            &Error::usage(CLI.name, format!("unexpected argument {extra}")),
            false,
        );
    }
    if args.dry_run {
        CLI.dry_run(&[
            "drive the LED the device description names (indicators, role status)".into(),
            format!(
                "create {} and follow it",
                blackbird_platform::run::LED_REQUESTS
            ),
        ]);
    }
    #[cfg(target_os = "linux")]
    if let Err(e) = blackbird_apps_statusled::linux::run() {
        CLI.exit(
            &Error::new(
                "device.io",
                e.to_string(),
                "it needs the LED class devices of the device description and write access to /run/blackbird",
                "systemctl restart blackbird-statusled.service",
            ),
            false,
        );
    }
    #[cfg(not(target_os = "linux"))]
    CLI.exit(
        &Error::new(
            "platform.unsupported",
            "the status LED service runs on Linux only",
            "run it on a Blackbird OS device or the virtual T1",
            "opendap deploy",
        ),
        false,
    );
}
