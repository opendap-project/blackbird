//! The command-line contract of Blackbird OS programs (command standard §5, device binaries): `--help` with usage
//! on stdout and exit 0, an unknown flag as `input.invalid` with exit 2, errors with a stable dotted code, a hint
//! and a fix (text on stderr; `opendap.error/v1` on stdout with `--json`), `--dry-run` for every program that
//! changes state, and exit statuses 0, 1 and 2 only. Each program declares its name, summary, usage and the
//! flags it takes; this module does the rest, so no program writes the contract by hand.

use std::fmt::Write as _;

/// A program's command line: what `--help` prints and which flags it accepts besides `--help`.
pub struct Spec {
    /// The program's name as installed (`/usr/lib/blackbird/<name>`), the first word of every message.
    pub name: &'static str,
    /// One line: what the program does.
    pub summary: &'static str,
    /// The usage lines after the summary (arguments, commands, examples).
    pub usage: &'static str,
    /// Whether it takes `--dry-run` (every program that changes state does).
    pub dry_run: bool,
    /// Whether it takes `--json` (every program that reports something does).
    pub json: bool,
    /// Other flags it takes, each with the number of values it consumes (`("--qmp", 1)`).
    pub flags: &'static [(&'static str, usize)],
}

/// The parsed command line: the standard flags and everything else in order.
#[derive(Debug, Default, PartialEq, Eq)]
pub struct Args {
    pub json: bool,
    pub dry_run: bool,
    /// Positional arguments and the program's own flags with their values, in order; after `--`, everything.
    pub rest: Vec<String>,
}

/// An error an agent can act on: a stable dotted code, a message, a hint and a command that fixes it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Error {
    pub code: String,
    pub message: String,
    pub hint: String,
    pub fix: String,
    /// 1 for a failure, 2 for a usage error.
    pub status: i32,
}

impl Error {
    pub fn new(
        code: &str,
        message: impl Into<String>,
        hint: impl Into<String>,
        fix: impl Into<String>,
    ) -> Self {
        Error {
            code: code.into(),
            message: message.into(),
            hint: hint.into(),
            fix: fix.into(),
            status: 1,
        }
    }

    /// A usage error (`input.invalid`, exit 2).
    pub fn usage(name: &str, message: impl Into<String>) -> Self {
        Error {
            code: "input.invalid".into(),
            message: message.into(),
            hint: format!("the usage is in {name} --help"),
            fix: format!("{name} --help"),
            status: 2,
        }
    }

    /// The text form, for stderr: `<name>: error <code>: <message>`, then the hint and the fix.
    pub fn text(&self, name: &str) -> String {
        format!(
            "{name}: error {}: {}\n  hint: {}\n  fix: {}",
            self.code, self.message, self.hint, self.fix
        )
    }

    /// The `opendap.error/v1` document, for stdout under `--json`.
    pub fn json(&self) -> String {
        format!(
            "{{\"schema\": \"opendap.error/v1\", \"ok\": false, \"error\": {{\"code\": {}, \"message\": {}, \"hint\": {}, \"fix\": [{{\"command\": {}}}]}}}}",
            quote(&self.code),
            quote(&self.message),
            quote(&self.hint),
            quote(&self.fix)
        )
    }
}

/// What parsing ends in when the program should not run: help to print, or an error.
#[derive(Debug, PartialEq, Eq)]
pub enum Stop {
    Help(String),
    Error(Error),
}

impl Spec {
    /// The help text: `<name>: <summary>`, the usage, and the standard flags the program takes.
    pub fn help(&self) -> String {
        let mut out = format!(
            "{}: {}\n\n{}\n",
            self.name,
            self.summary,
            self.usage.trim_end()
        );
        out.push_str("\nOptions:\n  -h, --help   show this help and exit\n");
        if self.json {
            out.push_str("  --json       machine-readable output (errors as opendap.error/v1)\n");
        }
        if self.dry_run {
            out.push_str("  --dry-run    say what would change, change nothing\n");
        }
        out
    }

    /// Parses `args` (without the program name). `--help` stops with the help; a flag the program does not take
    /// stops with `input.invalid`.
    pub fn parse<I: IntoIterator<Item = String>>(&self, args: I) -> Result<Args, Stop> {
        let mut out = Args::default();
        let mut it = args.into_iter();
        while let Some(a) = it.next() {
            match a.as_str() {
                "-h" | "--help" => return Err(Stop::Help(self.help())),
                "--json" if self.json => out.json = true,
                "--dry-run" if self.dry_run => out.dry_run = true,
                "--" => {
                    out.rest.push(a);
                    out.rest.extend(it.by_ref());
                }
                f if f.starts_with('-') && f.len() > 1 => {
                    let Some(&(flag, n)) = self.flags.iter().find(|(name, _)| *name == f) else {
                        return Err(Stop::Error(Error::usage(
                            self.name,
                            format!("unknown flag {f}"),
                        )));
                    };
                    out.rest.push(flag.to_string());
                    for _ in 0..n {
                        match it.next() {
                            Some(v) => out.rest.push(v),
                            None => {
                                return Err(Stop::Error(Error::usage(
                                    self.name,
                                    format!("{f} needs a value"),
                                )));
                            }
                        }
                    }
                }
                _ => out.rest.push(a),
            }
        }
        Ok(out)
    }

    /// Parses the process's own arguments; on `--help` or a usage error, prints and exits (0 or 2).
    pub fn args(&self) -> Args {
        let json = std::env::args().any(|a| a == "--json");
        match self.parse(std::env::args().skip(1)) {
            Ok(a) => a,
            Err(Stop::Help(h)) => {
                print!("{h}");
                std::process::exit(0);
            }
            Err(Stop::Error(e)) => self.exit(&e, json),
        }
    }

    /// Reports `e` (text on stderr, and the JSON document on stdout under `--json`) and exits with its status.
    pub fn exit(&self, e: &Error, json: bool) -> ! {
        eprintln!("{}", e.text(self.name));
        if json {
            println!("{}", e.json());
        }
        std::process::exit(e.status.clamp(1, 2));
    }

    /// Under `--dry-run`: says what the program would do, on stderr, and exits 0 without doing it.
    pub fn dry_run(&self, actions: &[String]) -> ! {
        let mut out = format!("{}: --dry-run: nothing changed; it would:\n", self.name);
        for a in actions {
            let _ = writeln!(out, "  - {a}");
        }
        eprint!("{out}");
        std::process::exit(0);
    }
}

fn quote(s: &str) -> String {
    let mut out = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            c if (c as u32) < 0x20 => {
                let _ = write!(out, "\\u{:04x}", c as u32);
            }
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    const SPEC: Spec = Spec {
        name: "demo",
        summary: "a demonstration program",
        usage: "usage: demo [--qmp PATH] [ARG…]",
        dry_run: true,
        json: true,
        flags: &[("--qmp", 1), ("--no-frame", 0)],
    };

    fn parse(a: &[&str]) -> Result<Args, Stop> {
        SPEC.parse(a.iter().map(|s| s.to_string()))
    }

    #[test]
    fn help_starts_with_the_name_and_summary_and_lists_the_standard_flags() {
        let Err(Stop::Help(h)) = parse(&["x", "--help"]) else {
            panic!("no help")
        };
        assert!(h.starts_with("demo: a demonstration program\n"));
        assert!(h.contains("usage: demo") && h.contains("--dry-run") && h.contains("--json"));
        assert_eq!(parse(&["-h"]), Err(Stop::Help(SPEC.help())));
    }

    #[test]
    fn an_unknown_flag_is_input_invalid_with_exit_two() {
        let Err(Stop::Error(e)) = parse(&["--nope"]) else {
            panic!("accepted")
        };
        assert_eq!((e.code.as_str(), e.status), ("input.invalid", 2));
        assert_eq!(e.fix, "demo --help");
    }

    #[test]
    fn standard_and_own_flags_parse_in_order() {
        let a = parse(&[
            "--json",
            "--qmp",
            "/tmp/q",
            "pos",
            "--no-frame",
            "--dry-run",
        ])
        .unwrap();
        assert!(a.json && a.dry_run);
        assert_eq!(a.rest, ["--qmp", "/tmp/q", "pos", "--no-frame"]);
    }

    #[test]
    fn a_flag_without_its_value_is_a_usage_error() {
        let Err(Stop::Error(e)) = parse(&["--qmp"]) else {
            panic!("accepted")
        };
        assert!(e.message.contains("--qmp needs a value"));
    }

    #[test]
    fn everything_after_the_separator_is_passed_on() {
        let a = parse(&["--", "--weird", "-x"]).unwrap();
        assert_eq!(a.rest, ["--", "--weird", "-x"]);
    }

    #[test]
    fn flags_a_program_does_not_take_are_refused() {
        let quiet = Spec {
            dry_run: false,
            json: false,
            ..SPEC
        };
        assert!(matches!(
            quiet.parse(["--dry-run".to_string()]),
            Err(Stop::Error(_))
        ));
        assert!(!quiet.help().contains("--dry-run"));
    }

    #[test]
    fn errors_render_as_text_and_as_an_error_document() {
        let e = Error::new(
            "display.busy",
            "the \"display\" is held",
            "stop the other program",
            "systemctl stop x",
        );
        assert_eq!(
            e.text("demo"),
            "demo: error display.busy: the \"display\" is held\n  hint: stop the other program\n  fix: systemctl stop x"
        );
        assert_eq!(
            e.json(),
            r#"{"schema": "opendap.error/v1", "ok": false, "error": {"code": "display.busy", "message": "the \"display\" is held", "hint": "stop the other program", "fix": [{"command": "systemctl stop x"}]}}"#
        );
    }
}
