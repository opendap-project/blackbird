//! `emulator-hw`: the virtual board's faceplate hardware service's command line (the service is
//! the library).

use blackbird_emulator_bsp_hw::{board, ipc::DIR};

/// The command line (command standard §5, device binaries).
const CLI: blackbird_platform::cli::Spec = blackbird_platform::cli::Spec {
    name: "emulator-hw",
    summary: "the virtual board's status LED, ambient light sensor and microphone light, as uhid devices",
    usage: "usage: emulator-hw [--dry-run]\n\nRuns as the board's service (blackbird-emulator-hw.service) inside the virtual T1's guest.",
    dry_run: true,
    json: false,
    flags: &[],
};

fn main() {
    let args = CLI.args();
    if args.dry_run {
        CLI.dry_run(&[
            "create two uhid devices (/dev/uhid): a blink(1) LED and an ambient light sensor"
                .into(),
            format!("publish the LED, the light and the microphone state under {DIR}"),
        ]);
    }
    if let Some(extra) = args.rest.first() {
        CLI.exit(
            &blackbird_platform::cli::Error::usage(
                CLI.name,
                format!("unexpected argument {extra}"),
            ),
            false,
        );
    }
    if let Err(e) = board::run() {
        CLI.exit(
            &blackbird_platform::cli::Error::new(
                "device.io",
                e.to_string(),
                "it needs /dev/uhid and write access to /run/blackbird (it runs as the board's service, as root)",
                "systemctl restart blackbird-emulator-hw.service",
            ),
            false,
        );
    }
}
