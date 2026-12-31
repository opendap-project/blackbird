//! The status LED's model (T1 controls spec §2): the states that may apply, how each lights the LED,
//! and which one shows. No I/O: the adapters read the inputs (`inputs`) and drive the LED (`leds`).

use std::time::Duration;

#[cfg(test)]
use blackbird_device::ColorFamily;

/// How a state lights the LED (§2.1).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Pattern {
    Solid,
    /// A slow fade in and out, 2 s period.
    Breathing,
    /// 1 Hz, 50 % duty.
    SlowBlink,
    /// 4 Hz, 50 % duty.
    FastBlink,
    /// One 100 ms flash every 3 s (activity, §2.2 state 10).
    Pulse,
}

impl Pattern {
    fn parse(word: &str) -> Option<Self> {
        Some(match word {
            "solid" => Pattern::Solid,
            "breathing" => Pattern::Breathing,
            "slow-blink" => Pattern::SlowBlink,
            "fast-blink" => Pattern::FastBlink,
            "pulse" => Pattern::Pulse,
            _ => return None,
        })
    }

    /// The brightness, 0 to 1, `t` into the pattern, and how long it stays so (`None`: for
    /// good), at the OS's timings ([`crate::table::Timings`] gives a device's).
    pub fn at(self, t: Duration) -> (f32, Option<Duration>) {
        crate::table::Timings::default().at(self, t)
    }
}

/// What the LED shows: a colour (r, g, b) and its pattern.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Show {
    pub rgb: [u8; 3],
    pub pattern: Pattern,
}

// IEC 60073 colours (§2), the OS's values on an RGB LED (crate::table::default_rgb).
#[cfg(test)]
const RED: [u8; 3] = crate::table::default_rgb(ColorFamily::Red);
#[cfg(test)]
const AMBER: [u8; 3] = crate::table::default_rgb(ColorFamily::Amber);
#[cfg(test)]
const GREEN: [u8; 3] = crate::table::default_rgb(ColorFamily::Green);
#[cfg(test)]
const BLUE: [u8; 3] = crate::table::default_rgb(ColorFamily::Blue);

/// Battery thresholds, in percent: Android's defaults, low at 15 % and critical at 5 % (controls
/// spec §2.2; SYS-076).
pub const LOW_PERCENT: u8 = 15;
pub const CRITICAL_PERCENT: u8 = 5;

/// Every state that may apply now.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Inputs {
    pub fault: bool,
    pub updating: bool,
    pub recovery: bool,
    pub eject_first: bool,
    pub pairing: bool,
    pub activity: bool,
    pub booting: bool,
    /// The battery's charge, if there is a battery.
    pub battery: Option<u8>,
    pub charging: bool,
    /// On external power.
    pub external: bool,
    pub developer: Option<Show>,
}

/// The state with the highest priority that applies, as the LED shows it (§2.2), by the OS's own
/// table; `None` is normal operation: dark. A device's table is [`crate::table::Table::of`].
pub fn decide(i: &Inputs) -> Option<Show> {
    crate::table::Table::default().decide(i)
}

/// A developer's request: `r g b [pattern]`.
pub fn parse_developer(text: &str) -> Option<Show> {
    let words: Vec<&str> = text.split_whitespace().collect();
    let c = |i: usize| words.get(i).and_then(|w| w.parse::<u8>().ok());
    let pattern = match words.get(3) {
        Some(w) => Pattern::parse(w)?,
        None => Pattern::Solid,
    };
    Some(Show {
        rgb: [c(0)?, c(1)?, c(2)?],
        pattern,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_highest_priority_wins() {
        let mut i = Inputs {
            booting: true,
            charging: true,
            external: true,
            battery: Some(40),
            ..Default::default()
        };
        assert_eq!(
            decide(&i),
            Some(Show {
                rgb: AMBER,
                pattern: Pattern::Solid
            }),
            "charging over booting"
        );
        i.updating = true;
        assert_eq!(decide(&i).unwrap().pattern, Pattern::Breathing);
        assert_eq!(decide(&i).unwrap().rgb, BLUE);
        i.fault = true;
        assert_eq!(
            decide(&i),
            Some(Show {
                rgb: RED,
                pattern: Pattern::FastBlink
            })
        );
    }

    #[test]
    fn the_battery_warns_only_while_discharging() {
        let mut i = Inputs {
            battery: Some(4),
            ..Default::default()
        };
        assert_eq!(
            decide(&i),
            Some(Show {
                rgb: RED,
                pattern: Pattern::SlowBlink
            })
        );
        i.battery = Some(12);
        assert_eq!(
            decide(&i),
            Some(Show {
                rgb: AMBER,
                pattern: Pattern::SlowBlink
            })
        );
        i.charging = true;
        i.external = true;
        assert_eq!(
            decide(&i),
            Some(Show {
                rgb: AMBER,
                pattern: Pattern::Solid
            })
        );
        i.charging = false;
        i.battery = Some(100);
        assert_eq!(
            decide(&i),
            Some(Show {
                rgb: GREEN,
                pattern: Pattern::Solid
            })
        );
        i.external = false;
        assert_eq!(decide(&i), None, "normal operation is dark");
    }

    #[test]
    fn a_developer_never_overrides_priorities_one_to_five_and_takes_the_rest() {
        let dev = parse_developer("10 200 30 fast-blink");
        assert_eq!(
            dev,
            Some(Show {
                rgb: [10, 200, 30],
                pattern: Pattern::FastBlink
            })
        );
        let mut i = Inputs {
            developer: dev,
            ..Default::default()
        };
        assert_eq!(decide(&i), dev);
        i.recovery = true;
        assert_eq!(
            decide(&i),
            Some(Show {
                rgb: BLUE,
                pattern: Pattern::Solid
            })
        );
        assert_eq!(parse_developer("1 2"), None);
        assert_eq!(parse_developer("1 2 3 wobble"), None);
    }

    #[test]
    fn patterns_wake_only_while_they_change() {
        assert_eq!(Pattern::Solid.at(Duration::from_secs(9)), (1.0, None));
        assert_eq!(
            Pattern::SlowBlink.at(Duration::from_millis(200)),
            (1.0, Some(Duration::from_millis(300)))
        );
        assert_eq!(
            Pattern::SlowBlink.at(Duration::from_millis(700)),
            (0.0, Some(Duration::from_millis(300)))
        );
        assert_eq!(Pattern::Pulse.at(Duration::from_millis(50)).0, 1.0);
        assert_eq!(
            Pattern::Pulse.at(Duration::from_millis(150)),
            (0.0, Some(Duration::from_millis(2850)))
        );
        let (b, _) = Pattern::Breathing.at(Duration::from_millis(1000));
        assert!((b - 1.0).abs() < 1e-3, "full at half the period");
    }
}
