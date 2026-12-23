//! blackbird-emulator-audio: a virtual device's sound, recorded as the guest plays it and measured.
//!
//! The recording comes from QEMU's D-Bus audio (virtual-devices ADR 0003), the PCM the guest sent
//! its sound card, in the guest's own format, with nothing of the host in between: what it
//! measures is the device's software, not the host's audio.

use std::fs::File;
use std::io::{BufWriter, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, ExitCode};
use std::sync::{Arc, Mutex, mpsc};
use std::time::{Duration, Instant};

use blackbird_emulator_qemu_display::audio::{self, Sink};
use blackbird_services_audio_analysis::spectrum::{self, Spectrum};
use blackbird_services_audio_analysis::{
    Format, amplitude_db, compare, decode, decode_exact, power_db, tone, wav,
};

mod analyze;
mod cli;
mod exact;
mod picture;
mod record;

use analyze::*;
use cli::*;
use exact::*;
use picture::*;
use record::*;

fn main() -> ExitCode {
    let parsed = CLI.args();
    let mut args = parsed.rest;
    // The subcommands read --json themselves.
    if parsed.json {
        args.push("--json".into());
    }
    let rest = args.get(1..).unwrap_or_default();
    if parsed.dry_run {
        let out = opt(rest, "--out");
        CLI.dry_run(&[match (args.first().map(String::as_str), out) {
            (Some("record" | "spectrum" | "spectrogram"), Some(out)) => format!("write {out}"),
            _ => "write nothing (this command only reads)".into(),
        }]);
    }
    let r = match args.first().map(String::as_str) {
        Some("record") => record(rest),
        Some("analyze") => analyze(rest),
        Some("compare") => compare_files(rest),
        Some("spectrum") => spectrum_png(rest),
        Some("spectrogram") => spectrogram_png(rest),
        Some(other) => {
            let e = Error::usage(CLI.name, format!("unknown command {other}"));
            CLI.exit(&e, parsed.json)
        }
        None => {
            let e = Error::usage(CLI.name, "a command is needed");
            CLI.exit(&e, parsed.json)
        }
    };
    match r {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => fail(e, parsed.json),
    }
}
