//! Where the states come from: the battery and the charger (the `power_supply` class), whether the
//! composer has its first frame on screen, and the request files other services leave in
//! `/run/blackbird/statusled/requests/`, one per state while it lasts.

use std::{
    fs,
    path::{Path, PathBuf},
};

use blackbird_platform::{power_supply, run};

use crate::model::{Inputs, parse_developer};

/// Where the inputs are read: the power supplies, the request files and the composer's directory.
#[derive(Debug, Clone)]
pub struct Sources {
    pub power_supply: PathBuf,
    pub requests: PathBuf,
    /// The composer writes `ui-ready` there at its first frame on screen, and booting ends.
    pub composer: PathBuf,
}

impl Sources {
    /// The system's.
    pub fn system() -> Self {
        Sources {
            power_supply: power_supply::SYSFS.into(),
            requests: run::LED_REQUESTS.into(),
            composer: run::COMPOSER_DIR.into(),
        }
    }

    /// Booting lasts until the composer's first frame.
    pub fn booting(&self) -> bool {
        !self.composer.join("ui-ready").exists()
    }

    /// The battery, the charger and every request, as they are now.
    pub fn read(&self) -> Inputs {
        let supplies = power_supply::read_from(&self.power_supply);
        let req = |name: &str| self.requests.join(name).exists();
        Inputs {
            booting: self.booting(),
            battery: supplies.battery.map(|b| b.level),
            charging: supplies.battery.is_some_and(|b| b.charging),
            external: supplies.external,
            fault: req("fault"),
            updating: req("updating"),
            recovery: req("recovery"),
            eject_first: req("eject-first"),
            pairing: req("pairing"),
            activity: req("activity"),
            developer: read(&self.requests.join("developer")).and_then(|t| parse_developer(&t)),
        }
    }
}

fn read(path: &Path) -> Option<String> {
    fs::read_to_string(path).ok().map(|s| s.trim().to_string())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::leds::fixture;
    use crate::model::{Pattern, Show};

    fn sources(name: &str) -> Sources {
        let root = fixture::dir(name);
        let s = Sources {
            power_supply: root.join("power_supply"),
            requests: root.join("requests"),
            composer: root.join("composer"),
        };
        for d in [&s.power_supply, &s.requests, &s.composer] {
            fs::create_dir_all(d).unwrap();
        }
        s
    }

    fn supply(s: &Sources, name: &str, files: &[(&str, &str)]) {
        let d = s.power_supply.join(name);
        fs::create_dir_all(&d).unwrap();
        for (f, v) in files {
            fs::write(d.join(f), format!("{v}\n")).unwrap();
        }
    }

    #[test]
    fn nothing_but_booting_on_an_empty_tree() {
        let s = sources("empty");
        assert_eq!(
            s.read(),
            Inputs {
                booting: true,
                ..Default::default()
            }
        );
        fs::write(s.composer.join("ui-ready"), "").unwrap();
        assert_eq!(s.read(), Inputs::default());
    }

    #[test]
    fn the_battery_and_the_charger_come_from_power_supply() {
        let s = sources("power");
        supply(
            &s,
            "battery",
            &[
                ("type", "Battery"),
                ("capacity", "42"),
                ("status", "Charging"),
            ],
        );
        supply(&s, "usb", &[("type", "USB"), ("online", "1")]);
        let i = s.read();
        assert_eq!((i.battery, i.charging, i.external), (Some(42), true, true));
    }

    #[test]
    fn each_request_file_is_its_state() {
        let s = sources("requests");
        for f in [
            "fault",
            "updating",
            "recovery",
            "eject-first",
            "pairing",
            "activity",
        ] {
            fs::write(s.requests.join(f), "").unwrap();
        }
        fs::write(s.requests.join("developer"), "1 2 3 pulse\n").unwrap();
        let i = s.read();
        assert!(i.fault && i.updating && i.recovery && i.eject_first && i.pairing && i.activity);
        assert_eq!(
            i.developer,
            Some(Show {
                rgb: [1, 2, 3],
                pattern: Pattern::Pulse
            })
        );
        fs::write(s.requests.join("developer"), "nonsense").unwrap();
        assert_eq!(s.read().developer, None);
    }
}
