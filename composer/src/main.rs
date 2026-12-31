//! `blackbird-composer`: the Blackbird OS composer (RFC 0012): the compositor, the input pipeline and the
//! interface primitives' runtime (system ADR 0002, ADR 0012; composer spec). The OS Shell is a
//! separate layer on top of it, not designed yet; the parts of it this process draws today (the
//! status bar, the power menu, toasts, the display's rules) are drafts that shape the primitives.
//!
//! This binary only reads its command line and runs the composer (the Rust crate architecture's
//! interface layer). The layers below it:
//! - `blackbird-composer-model`: the developer activities as data and the design tokens it draws with;
//! - `blackbird-composer-core`: its decisions, platform-agnostic and tested on any host;
//! - `blackbird-composer-adapters-smithay`: the display, input and system layers on Linux.
//!
//! Bring-up scope (development workflow, milestone M1):
//! - drives the display the hardware offers through DRM/KMS, with GBM and GLES, on a logind
//!   session through libseat;
//! - shows the product host full screen, and starts it (`blackbird-composer -- <command>`) until the
//!   orchestrator does;
//! - forwards touch to it;
//! - turns button codes into roles from the device description, never from key names in code.
//!
//! Not yet: places and gestures, the bus, presentation and the other protocols of spec §2. Those
//! land milestone by milestone.

use std::path::PathBuf;

use blackbird_platform::cli::Spec;

/// The command line (command standard §5, device binaries).
const CLI: Spec = Spec {
    name: "composer",
    summary: "the Blackbird OS composer: display, input and the interface primitives' runtime",
    usage: "usage: composer [--dry-run] [--description FILE] [-- COMMAND...]\n\n  --description FILE   the device description (default: the one the hardware hands over at boot)\n  -- COMMAND...        the product host to start once the display is up",
    dry_run: true,
    json: false,
    flags: &[("--description", 1)],
};

/// The device description and the product host to start, from the command line; `--dry-run` says
/// what the composer would do and exits.
fn args() -> (PathBuf, Vec<String>) {
    let mut description = blackbird_device::locate::find()
        .unwrap_or_else(|| PathBuf::from(blackbird_device::locate::SEARCH_PATHS[0]));
    let mut client = Vec::new();
    let parsed = CLI.args();
    let mut it = parsed.rest.into_iter();
    while let Some(arg) = it.next() {
        match arg.as_str() {
            // The parser guarantees the value.
            "--description" => description = it.next().map(PathBuf::from).unwrap_or(description),
            "--" => {
                client = it.collect();
                break;
            }
            other => CLI.exit(
                &blackbird_platform::cli::Error::usage(
                    CLI.name,
                    format!("unexpected argument {other}"),
                ),
                false,
            ),
        }
    }
    if parsed.dry_run {
        CLI.dry_run(&[
            format!(
                "take the display and input devices, with {} as the device description",
                description.display()
            ),
            format!("write its run state under {}", blackbird_platform::run::DIR),
            if client.is_empty() {
                "start the product host".into()
            } else {
                format!("start {}", client.join(" "))
            },
        ]);
    }
    (description, client)
}

#[cfg(target_os = "linux")]
fn main() {
    let (description, client) = args();
    blackbird_composer_adapters_smithay::main(blackbird_composer_adapters_smithay::Args {
        description,
        client,
    });
}

#[cfg(not(target_os = "linux"))]
fn main() {
    let _ = args();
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
