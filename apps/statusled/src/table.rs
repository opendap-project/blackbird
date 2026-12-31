//! What the LED shows for each state, in priority order, and how each pattern runs: from the device
//! description's `status_led` section and its status indicator's `rgb` values (RFC 0024), each
//! falling back to the OS's own values (`Table::default`, the T1 controls spec §2 as written
//! before devices stated it).

use std::time::Duration;

use blackbird_device::{
    ColorFamily, Description, IndicatorRgb, IndicatorRole, PatternId, StateId, StatusLed,
};

use crate::model::{CRITICAL_PERCENT, Inputs, LOW_PERCENT, Pattern, Show};

/// IEC 60073 colour families on an RGB LED, the OS's values (§2): red danger or fault, amber
/// warning or abnormal, green normal, blue action required, white neutral information. Amber is
/// red with some green.
pub const fn default_rgb(family: ColorFamily) -> [u8; 3] {
    match family {
        ColorFamily::Red => [255, 0, 0],
        ColorFamily::Amber => [255, 96, 0],
        ColorFamily::Green => [0, 255, 0],
        ColorFamily::Blue => [0, 0, 255],
        ColorFamily::White => [255, 255, 255],
    }
}

/// How long each pattern's phases last, in milliseconds.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Timings {
    pub breathing_period: u64,
    /// (period, on)
    pub slow_blink: (u64, u64),
    pub fast_blink: (u64, u64),
    /// (every, on): one flash every so often.
    pub pulse: (u64, u64),
}

impl Default for Timings {
    /// Breathing 2 s; slow blink 1 Hz and fast blink 4 Hz at 50 % duty; one 100 ms pulse every 3 s.
    fn default() -> Self {
        Timings {
            breathing_period: 2000,
            slow_blink: (1000, 500),
            fast_blink: (250, 125),
            pulse: (3000, 100),
        }
    }
}

impl Timings {
    /// The brightness, 0 to 1, `t` into the pattern, and how long it stays so (`None`: for good).
    pub fn at(&self, pattern: Pattern, t: Duration) -> (f32, Option<Duration>) {
        let ms = t.as_millis() as u64;
        let square = |(period, on): (u64, u64)| {
            let p = ms % period;
            if p < on {
                (1.0, Some(Duration::from_millis(on - p)))
            } else {
                (0.0, Some(Duration::from_millis(period - p)))
            }
        };
        match pattern {
            Pattern::Solid => (1.0, None),
            Pattern::SlowBlink => square(self.slow_blink),
            Pattern::FastBlink => square(self.fast_blink),
            Pattern::Pulse => square(self.pulse),
            // 25 steps a second: smooth to the eye, and only while it breathes.
            Pattern::Breathing => {
                let period = self.breathing_period.max(1);
                let phase = (ms % period) as f32 / period as f32;
                (
                    (1.0 - (phase * std::f32::consts::TAU).cos()) / 2.0,
                    Some(Duration::from_millis(40)),
                )
            }
        }
    }
}

/// The states in priority order, each with what it shows (`None`: the developer's own), the
/// battery thresholds and the pattern timings.
#[derive(Debug, Clone, PartialEq)]
pub struct Table {
    pub states: Vec<(StateId, Option<Show>)>,
    pub low_percent: u8,
    pub critical_percent: u8,
    pub timings: Timings,
}

impl Default for Table {
    fn default() -> Self {
        use ColorFamily::*;
        use StateId::*;
        let s = |id, family, pattern| {
            (
                id,
                Some(Show {
                    rgb: default_rgb(family),
                    pattern,
                }),
            )
        };
        Table {
            states: vec![
                s(Fault, Red, Pattern::FastBlink),
                s(BatteryCritical, Red, Pattern::SlowBlink),
                s(Updating, Blue, Pattern::Breathing),
                s(Recovery, Blue, Pattern::Solid),
                s(VolumeHandedOver, Blue, Pattern::SlowBlink),
                s(BatteryLow, Amber, Pattern::SlowBlink),
                s(Charging, Amber, Pattern::Solid),
                s(Charged, Green, Pattern::Solid),
                s(Pairing, Blue, Pattern::FastBlink),
                s(Activity, White, Pattern::Pulse),
                s(Booting, White, Pattern::Breathing),
                (Developer, None),
            ],
            low_percent: LOW_PERCENT,
            critical_percent: CRITICAL_PERCENT,
            timings: Timings::default(),
        }
    }
}

fn pattern(id: PatternId) -> Pattern {
    match id {
        PatternId::Solid => Pattern::Solid,
        PatternId::Breathing => Pattern::Breathing,
        PatternId::SlowBlink => Pattern::SlowBlink,
        PatternId::FastBlink => Pattern::FastBlink,
        PatternId::SinglePulse => Pattern::Pulse,
    }
}

impl Table {
    /// The device's table: its `status_led` section where it has one, its LED's RGB values where it
    /// states them, the OS's for the rest.
    pub fn of(d: &Description) -> Self {
        let rgb = d
            .indicator(IndicatorRole::Status)
            .and_then(|i| i.rgb)
            .unwrap_or_default();
        match &d.status_led {
            Some(led) => Table::from_section(led, &rgb),
            None => Table::default().recolored(&rgb),
        }
    }

    fn from_section(led: &StatusLed, rgb: &IndicatorRgb) -> Self {
        let mut states: Vec<_> = led.states.clone();
        states.sort_by_key(|s| s.priority);
        let mut timings = Timings::default();
        for p in &led.patterns {
            match (p.id, p.period_ms, p.on_ms) {
                (PatternId::Breathing, Some(period), _) => timings.breathing_period = period,
                (PatternId::SlowBlink, Some(period), Some(on)) => timings.slow_blink = (period, on),
                (PatternId::FastBlink, Some(period), Some(on)) => timings.fast_blink = (period, on),
                (PatternId::SinglePulse, _, Some(on)) => timings.pulse.1 = on,
                _ => {}
            }
        }
        if let Some(every) = states.iter().find_map(|s| s.every_ms) {
            timings.pulse.0 = every;
        }
        let shown = |family: ColorFamily, p: PatternId| Show {
            rgb: rgb.get(family).unwrap_or_else(|| default_rgb(family)),
            pattern: pattern(p),
        };
        Table {
            states: states
                .iter()
                .map(|s| (s.id, s.color.zip(s.pattern).map(|(c, p)| shown(c, p))))
                .collect(),
            low_percent: led.battery_low_percent,
            critical_percent: led.battery_critical_percent,
            timings,
        }
    }

    /// The OS's table with the LED's own RGB values where it states them.
    fn recolored(mut self, rgb: &IndicatorRgb) -> Self {
        let families = [
            ColorFamily::Red,
            ColorFamily::Amber,
            ColorFamily::Green,
            ColorFamily::Blue,
            ColorFamily::White,
        ];
        for (_, show) in self.states.iter_mut() {
            if let Some(s) = show
                && let Some(f) = families.into_iter().find(|f| default_rgb(*f) == s.rgb)
            {
                s.rgb = rgb.get(f).unwrap_or(s.rgb);
            }
        }
        self
    }

    /// The state with the highest priority that applies, as the LED shows it (§2.2); `None` is
    /// normal operation: dark.
    pub fn decide(&self, i: &Inputs) -> Option<Show> {
        let discharging = !i.charging && !i.external;
        let applies = |id: StateId| match id {
            StateId::Fault => i.fault,
            StateId::BatteryCritical => {
                discharging && i.battery.is_some_and(|b| b <= self.critical_percent)
            }
            StateId::Updating => i.updating,
            StateId::Recovery => i.recovery,
            StateId::VolumeHandedOver => i.eject_first,
            StateId::BatteryLow => discharging && i.battery.is_some_and(|b| b <= self.low_percent),
            StateId::Charging => i.charging,
            StateId::Charged => i.external && !i.charging && i.battery.is_some_and(|b| b >= 100),
            StateId::Pairing => i.pairing,
            StateId::Activity => i.activity,
            StateId::Booting => i.booting,
            StateId::Developer => i.developer.is_some(),
        };
        self.states
            .iter()
            .find(|(id, _)| applies(*id))
            .and_then(|(_, show)| show.or(i.developer))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const VIRTUAL_T1: &str = include_str!("../../../device/fixtures/virtual-t1.toml");

    fn every_input() -> Vec<Inputs> {
        let mut out = Vec::new();
        for bits in 0u32..(1 << 9) {
            let b = |n: u32| bits & (1u32 << n) != 0;
            for battery in [None, Some(3), Some(10), Some(40), Some(100)] {
                out.push(Inputs {
                    fault: b(0),
                    updating: b(1),
                    recovery: b(2),
                    eject_first: b(3),
                    pairing: b(4),
                    activity: b(5),
                    booting: b(6),
                    charging: b(7),
                    external: b(8),
                    battery,
                    developer: crate::model::parse_developer("1 2 3"),
                });
            }
        }
        out
    }

    #[test]
    fn the_t1_description_gives_the_os_defaults() {
        let d = Description::parse(VIRTUAL_T1).unwrap();
        assert_eq!(Table::of(&d), Table::default());
        for i in every_input() {
            assert_eq!(Table::of(&d).decide(&i), crate::model::decide(&i), "{i:?}");
        }
    }

    #[test]
    fn a_description_changes_colours_thresholds_and_timings() {
        let text = VIRTUAL_T1
            .replace(
                "linux = \"thingm*\"",
                "linux = \"thingm*\"\nrgb = { amber = [200, 50, 0] }",
            )
            .replace("battery_low_percent = 15", "battery_low_percent = 20")
            .replace("every_ms = 3000", "every_ms = 5000");
        let t = Table::of(&Description::parse(&text).unwrap());
        let low = Inputs {
            battery: Some(18),
            ..Default::default()
        };
        assert_eq!(
            t.decide(&low),
            Some(Show {
                rgb: [200, 50, 0],
                pattern: Pattern::SlowBlink
            })
        );
        assert_eq!(t.timings.pulse, (5000, 100));
    }

    #[test]
    fn without_the_section_the_os_table_takes_the_leds_colours() {
        let text = VIRTUAL_T1.replace(
            "linux = \"thingm*\"",
            "linux = \"thingm*\"\nrgb = { red = [180, 0, 0] }",
        );
        let section = text.find("[status_led]").unwrap();
        let mut d = Description::parse(&text[..section]).unwrap();
        d.presses = None;
        let fault = Inputs {
            fault: true,
            ..Default::default()
        };
        assert_eq!(Table::of(&d).decide(&fault).unwrap().rgb, [180, 0, 0]);
    }

    #[test]
    fn timings_match_the_patterns() {
        assert_eq!(
            Timings::default().at(Pattern::SlowBlink, Duration::from_millis(200)),
            Pattern::SlowBlink.at(Duration::from_millis(200))
        );
    }
}
