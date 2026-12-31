mod backend;
mod controls;
mod input;
mod key_names;
mod layers;
mod power;
mod screenshot;
mod splash;
mod state;
mod status;
mod touches;

use std::{path::PathBuf, process::Command, time::Instant};

use blackbird_device::Description;
use calloop::signals::{Signal, Signals};
use smithay::reexports::{calloop::EventLoop, wayland_server::Display};
use tracing::{error, info, warn};
use tracing_subscriber::{EnvFilter, prelude::*};

use state::Composer;

/// The program of the activity the flag asks for (`BLACKBIRD_ACTIVITY`, or the name in
/// `/run/blackbird/composer/activity`), from the activities the composer knows (`activities.toml`).
fn activity() -> Option<String> {
    let env = std::env::var("BLACKBIRD_ACTIVITY").ok();
    let file = std::fs::read_to_string(blackbird_platform::run::ACTIVITY).ok();
    let list = blackbird_composer_model::activities::catalogue();
    match blackbird_composer_model::activities::choose(&list, env.as_deref(), file.as_deref()) {
        blackbird_composer_model::activities::Choice::Product => None,
        blackbird_composer_model::activities::Choice::Start(a) => Some(a.program.clone()),
        blackbird_composer_model::activities::Choice::Unknown { name, known } => {
            error!(name, ?known, "no such activity: starting the product");
            None
        }
    }
}

/// What the composer runs with, from its command line (the binary's `main.rs`).
pub struct Args {
    /// The device description.
    pub description: PathBuf,
    /// The product host, started once the display is up, until the orchestrator starts it.
    pub client: Vec<String>,
}

fn logging() {
    let filter = EnvFilter::try_from_default_env().unwrap_or_else(|_| EnvFilter::new("info"));
    let registry = tracing_subscriber::registry().with(filter);
    // Native journal fields on the device (ADR 0008); plain stderr elsewhere.
    match tracing_journald::layer() {
        Ok(journald) if std::env::var_os("JOURNAL_STREAM").is_some() => {
            registry.with(journald).init()
        }
        _ => registry
            .with(tracing_subscriber::fmt::layer().with_writer(std::io::stderr))
            .init(),
    }
}

/// Runs the composer on this Linux system until it is asked to stop.
pub fn main(args: Args) {
    logging();
    // The boot modes the power menu offers, fetched now so opening the menu never waits (T1-047).
    crate::linux::power::client().prefetch_modes();

    let description = match std::fs::read_to_string(&args.description)
        .map_err(|e| e.to_string())
        .and_then(|text| Description::parse(&text).map_err(|e| e.to_string()))
    {
        Ok(d) => d,
        Err(err) => {
            error!(path = %args.description.display(), %err, "device description");
            std::process::exit(1);
        }
    };
    info!(device = %description.identity.id, "starting");

    let mut event_loop: EventLoop<'static, Composer> = EventLoop::try_new().expect("event loop");
    let display: Display<Composer> = Display::new().expect("Wayland display");
    let mut composer = Composer::new(event_loop.handle(), display, description);

    if let Err(err) = backend::init(&mut composer) {
        error!(%err, "display");
        std::process::exit(1);
    }
    info!(socket = ?composer.socket_name, "listening");

    // Asked to stop (systemd's SIGTERM): hand the display to the boot UI, then exit. Set up before
    // any thread starts, so every thread keeps these signals blocked for the event loop; the
    // product host, a child process, starts with them unblocked.
    let signals = Signals::new(&[Signal::SIGTERM, Signal::SIGINT]).expect("signals");
    event_loop
        .handle()
        .insert_source(signals, |_, _, composer| {
            if let Some(backend) = composer.backend.as_ref() {
                backend.hand_over();
            }
            info!("stopped");
            std::process::exit(0);
        })
        .expect("cannot watch for signals");

    // Until the orchestrator owns activities (ADR 0002), the composer supervises the product host: it
    // restarts it when it exits, and the display keeps the last frame meanwhile.
    // The activity flag, when set, starts that activity in place of the product.
    let client = match activity() {
        Some(program) => {
            info!(
                program = program.as_str(),
                "activity flag: starting it in place of the product"
            );
            vec![program.to_string()]
        }
        None => args.client,
    };
    if !client.is_empty() {
        supervise_product(client, composer.socket_name.clone());
    }

    event_loop
        .run(None, &mut composer, |composer| {
            let _ = composer.display_handle.flush_clients();
        })
        .expect("event loop");
    std::process::exit(1);
}

/// Runs the product host for as long as the composer runs, restarting it when it exits, after
/// blackbird_composer_core::restart's backoff.
fn supervise_product(command: Vec<String>, socket: std::ffi::OsString) {
    std::thread::Builder::new()
        .name("product-host".into())
        .spawn(move || {
            let (program, rest) = command.split_first().expect("a command");
            let mut backoff = blackbird_composer_core::restart::Backoff::default();
            loop {
                let started = Instant::now();
                let outcome = Command::new(program).args(rest).env("WAYLAND_DISPLAY", &socket).spawn().and_then(|mut child| {
                    info!(pid = child.id(), %program, "product host started");
                    child.wait()
                });
                let wait = backoff.after_exit(started.elapsed());
                match outcome {
                    Ok(status) => warn!(%status, restart_in_ms = wait.as_millis() as u64, "product host exited"),
                    Err(err) => error!(%err, %program, restart_in_ms = wait.as_millis() as u64, "product host"),
                }
                std::thread::sleep(wait);
            }
        })
        .expect("cannot start the product host's supervisor");
}
