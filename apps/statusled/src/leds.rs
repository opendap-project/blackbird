//! The LED class adapter (`/sys/class/leds`): the status LED the description names, RGB or one
//! colour, each channel written only when its level changes.

use std::{
    fs, io,
    path::{Path, PathBuf},
};

use blackbird_device::{Description, IndicatorColors, IndicatorRole};

/// Where the kernel lists the LEDs.
pub const SYSFS: &str = "/sys/class/leds";

/// One channel of the LED: its brightness file and its maximum.
pub struct Channel {
    path: PathBuf,
    max: u32,
    last: Option<u32>,
}

impl Channel {
    fn open(root: &Path, name: &str) -> io::Result<Self> {
        let dir = root.join(name);
        let max = fs::read_to_string(dir.join("max_brightness"))?
            .trim()
            .parse()
            .unwrap_or(255);
        // Nothing else drives it: no trigger left from the kernel's default.
        let _ = fs::write(dir.join("trigger"), "none");
        Ok(Channel {
            path: dir.join("brightness"),
            max,
            last: None,
        })
    }

    /// `level` 0–255, scaled to the channel; written only when it changes. False when the LED
    /// is gone (unplugged, its driver rebound).
    fn set(&mut self, level: f32) -> bool {
        let v = ((level / 255.0) * self.max as f32).round() as u32;
        if self.last == Some(v) {
            return true;
        }
        let ok = fs::write(&self.path, v.to_string()).is_ok();
        self.last = ok.then_some(v);
        ok
    }
}

/// The status LED.
pub enum Led {
    Rgb([Channel; 3]),
    Mono(Channel),
}

impl Led {
    /// The status LED the description names, under `root` (a LED class directory).
    pub fn of(d: &Description, root: &Path) -> io::Result<Led> {
        let i = d.indicator(IndicatorRole::Status).ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::NotFound,
                "the description names no status LED",
            )
        })?;
        let name = resolve(root, &i.linux)?;
        Ok(match i.colors {
            IndicatorColors::Rgb => Led::Rgb([
                Channel::open(root, &format!("{name}:red"))?,
                Channel::open(root, &format!("{name}:green"))?,
                Channel::open(root, &format!("{name}:blue"))?,
            ]),
            IndicatorColors::Mono => Led::Mono(Channel::open(root, &name)?),
        })
    }

    /// Shows `rgb` at `brightness` (0 to 1). False when the LED is gone.
    pub fn show(&mut self, rgb: [u8; 3], brightness: f32) -> bool {
        match self {
            Led::Rgb(ch) => ch
                .iter_mut()
                .zip(rgb)
                .fold(true, |ok, (c, v)| c.set(v as f32 * brightness) && ok),
            // One colour keeps the meaning through the pattern only (§2.2).
            Led::Mono(c) => c.set(if rgb == [0; 3] {
                0.0
            } else {
                255.0 * brightness
            }),
        }
    }
}

/// The LED class name the description gives, or with a trailing `*`, the first under `root` that
/// matches (a driver that numbers its devices, as hid-led does: `thingm*`).
pub fn resolve(root: &Path, name: &str) -> io::Result<String> {
    let Some(prefix) = name.strip_suffix('*') else {
        return Ok(name.to_string());
    };
    let mut found: Vec<String> = fs::read_dir(root)?
        .flatten()
        .map(|e| e.file_name().to_string_lossy().into_owned())
        .filter_map(|n| {
            let rest = n.strip_prefix(prefix)?;
            let digits = rest.split(':').next()?;
            (!digits.is_empty() && digits.bytes().all(|b| b.is_ascii_digit()))
                .then(|| format!("{prefix}{digits}"))
        })
        .collect();
    found.sort();
    found
        .into_iter()
        .next()
        .ok_or_else(|| io::Error::new(io::ErrorKind::NotFound, format!("no LED matches {name}")))
}

#[cfg(test)]
pub(crate) mod fixture {
    use std::{fs, path::PathBuf};

    /// A fresh directory under the system's temporary folder.
    pub fn dir(name: &str) -> PathBuf {
        let d =
            std::env::temp_dir().join(format!("blackbird-statusled-{name}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(&d).unwrap();
        d
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const VIRTUAL_T1: &str = include_str!("../../../device/fixtures/virtual-t1.toml");

    fn class_led(root: &Path, name: &str, max: u32) {
        let d = root.join(name);
        fs::create_dir_all(&d).unwrap();
        fs::write(d.join("max_brightness"), format!("{max}\n")).unwrap();
        fs::write(d.join("brightness"), "0").unwrap();
        fs::write(d.join("trigger"), "[default-on] none").unwrap();
    }

    fn brightness(root: &Path, name: &str) -> String {
        fs::read_to_string(root.join(name).join("brightness")).unwrap()
    }

    #[test]
    fn a_wildcard_takes_the_lowest_numbered_device() {
        let root = fixture::dir("resolve");
        for n in [
            "thingm12:red",
            "thingm3:red",
            "thingm3:green",
            "thingmx:red",
            "other0",
        ] {
            class_led(&root, n, 255);
        }
        assert_eq!(resolve(&root, "thingm*").unwrap(), "thingm12");
        assert_eq!(
            resolve(&root, "status").unwrap(),
            "status",
            "a plain name stays"
        );
        assert!(resolve(&root, "missing*").is_err());
    }

    #[test]
    fn the_described_rgb_led_is_driven_and_scaled() {
        let root = fixture::dir("rgb");
        for c in ["red", "green", "blue"] {
            class_led(&root, &format!("thingm0:{c}"), 100);
        }
        let d = Description::parse(VIRTUAL_T1).unwrap();
        let mut led = Led::of(&d, &root).unwrap();
        assert!(led.show([255, 96, 0], 1.0));
        assert_eq!(brightness(&root, "thingm0:red"), "100");
        assert_eq!(brightness(&root, "thingm0:green"), "38");
        assert_eq!(brightness(&root, "thingm0:blue"), "0");
        assert_eq!(
            fs::read_to_string(root.join("thingm0:red/trigger")).unwrap(),
            "none"
        );
    }

    #[test]
    fn a_mono_led_shows_any_colour_as_on() {
        let root = fixture::dir("mono");
        class_led(&root, "status", 1);
        let text = VIRTUAL_T1
            .replace("linux = \"thingm*\"", "linux = \"status\"")
            .replace("colors = \"rgb\"", "colors = \"mono\"");
        let d = Description::parse(&text).unwrap();
        let mut led = Led::of(&d, &root).unwrap();
        assert!(led.show([0, 0, 255], 1.0));
        assert_eq!(brightness(&root, "status"), "1");
        assert!(led.show([0; 3], 1.0));
        assert_eq!(brightness(&root, "status"), "0");
    }

    #[test]
    fn a_led_that_goes_is_reported() {
        let root = fixture::dir("gone");
        for c in ["red", "green", "blue"] {
            class_led(&root, &format!("thingm0:{c}"), 255);
        }
        let d = Description::parse(VIRTUAL_T1).unwrap();
        let mut led = Led::of(&d, &root).unwrap();
        fs::remove_dir_all(&root).unwrap();
        assert!(!led.show([255, 0, 0], 1.0));
        assert!(Led::of(&d, &root).is_err());
    }
}
