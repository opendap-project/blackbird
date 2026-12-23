//! `blackbird-apps-testbed`: the UI primitives activity's binary: the window, its arguments and the debug
//! UI flag; the logic is in the library (`wire`).

#[cfg(target_os = "linux")]
use blackbird_apps_testbed::watch_debug;
use blackbird_apps_testbed::{Blueprint, SCREENS, Testbed, debug_ui, description, wire};
use blackbird_platform::cli::{Error, Spec, Stop};
use slint::ComponentHandle;

/// The usage, with every screen the list has (screens.tsv), wrapped under the argument.
fn usage() -> String {
    let mut out = String::from("usage: testbed [SCREEN]\n  SCREEN   open that primitive's screen:");
    let mut width = 80;
    for (i, name) in SCREENS.iter().enumerate() {
        let item = if i + 1 < SCREENS.len() {
            format!("{name},")
        } else {
            name.to_string()
        };
        if width + 1 + item.len() > 80 {
            out.push_str("\n           ");
            width = 11;
        } else {
            out.push(' ');
            width += 1;
        }
        out.push_str(&item);
        width += item.len();
    }
    out
}

/// The command line (command standard §5, device binaries).
const CLI: Spec = Spec {
    name: "testbed",
    summary: "the UI primitives activity: one screen per primitive, for testing them on the device",
    usage: "",
    dry_run: true,
    json: false,
    flags: &[],
};

fn main() {
    let args = match CLI.parse(std::env::args().skip(1)) {
        Ok(a) => a,
        Err(Stop::Help(_)) => {
            print!("{}: {}\n\n{}\n", CLI.name, CLI.summary, usage());
            println!(
                "\nOptions:\n  -h, --help   show this help and exit\n  --dry-run    say what would change, change nothing"
            );
            return;
        }
        Err(Stop::Error(e)) => CLI.exit(&e, false),
    };
    let screen = match args.rest.as_slice() {
        [] => None,
        [s] if SCREENS.contains(&s.as_str()) => Some(s.clone()),
        [s, ..] => CLI.exit(
            &Error::usage(CLI.name, format!("no screen named {s}")),
            false,
        ),
    };
    if args.dry_run {
        CLI.dry_run(&[
            format!(
                "open the testbed window on {}",
                screen.as_deref().unwrap_or("its list of screens")
            ),
            "consume the debug jump requests written to /run/blackbird/testbed/debug-jump".into(),
        ]);
    }
    if let Err(e) = run(screen) {
        CLI.exit(
            &Error::new(
                "display.unavailable",
                e.to_string(),
                "it needs a display: the composer on the device, or a desktop session on a host",
                "testbed",
            ),
            false,
        );
    }
}

fn run(screen: Option<String>) -> Result<(), slint::PlatformError> {
    let ui = Testbed::new()?;
    if let Some(screen) = screen {
        ui.set_screen(screen.into());
    }
    ui.global::<Blueprint>().set_on(debug_ui());
    // The flag is watched (inotify, no polling): the blueprint switches in place, over whatever
    // state is on screen (screen, focus, scroll, locks), never restarting anything.
    #[cfg(target_os = "linux")]
    {
        let weak = ui.as_weak();
        std::thread::spawn(move || watch_debug(weak));
    }
    wire(&ui, description());
    ui.run()
}
