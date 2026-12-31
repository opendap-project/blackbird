//! The status LED's behaviour, as the device states it (`status_led`, hardware support spec §3;
//! RFC 0024): its patterns and their timings, its states by priority with the colour family and
//! pattern of each, the battery thresholds, and the highest priority a developer cannot override.
//! A description without the section leaves the OS's own (the status LED app's defaults).

use serde::Deserialize;

#[derive(Debug, Clone, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct StatusLed {
    /// Discharging at or below this charge, in percent: battery low.
    pub battery_low_percent: u8,
    /// Discharging at or below this charge, in percent: battery critical.
    pub battery_critical_percent: u8,
    /// A developer's request never shows over a state of this priority or a higher one (1 is the
    /// highest).
    pub protected_priority: u8,
    pub patterns: Vec<LedPattern>,
    /// Every state, each with a distinct priority; the one with the highest that applies shows.
    pub states: Vec<LedState>,
}

/// How a pattern lights the LED over time.
#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct LedPattern {
    pub id: PatternId,
    /// The period of a blink or a breath.
    pub period_ms: Option<u64>,
    /// How long a blink or a pulse is on.
    pub on_ms: Option<u64>,
}

#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq, Hash)]
#[serde(rename_all = "kebab-case")]
pub enum PatternId {
    Solid,
    Breathing,
    SlowBlink,
    FastBlink,
    SinglePulse,
}

#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct LedState {
    pub id: StateId,
    pub priority: u8,
    /// The colour family (IEC 60073); none for the developer's state, which brings its own.
    pub color: Option<ColorFamily>,
    pub pattern: Option<PatternId>,
    /// A single pulse's repeat.
    pub every_ms: Option<u64>,
}

/// The states the OS knows how to detect.
#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq, Hash)]
#[serde(rename_all = "kebab-case")]
pub enum StateId {
    Fault,
    BatteryCritical,
    Updating,
    Recovery,
    VolumeHandedOver,
    BatteryLow,
    Charging,
    Charged,
    Pairing,
    Activity,
    Booting,
    Developer,
}

/// IEC 60073 colour families: the RGB value of each is the LED's (`indicators`).
#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq, Hash)]
#[serde(rename_all = "kebab-case")]
pub enum ColorFamily {
    Red,
    Amber,
    Green,
    Blue,
    White,
}

impl StatusLed {
    pub fn pattern(&self, id: PatternId) -> Option<&LedPattern> {
        self.patterns.iter().find(|p| p.id == id)
    }

    /// What is wrong with the section, if anything.
    pub fn problem(&self) -> Option<String> {
        if self.battery_critical_percent >= self.battery_low_percent {
            return Some("battery_critical_percent is not below battery_low_percent".into());
        }
        let mut ids: Vec<PatternId> = self.patterns.iter().map(|p| p.id).collect();
        ids.sort_unstable_by_key(|p| *p as u8);
        if ids.windows(2).any(|w| w[0] == w[1]) {
            return Some("a pattern is listed twice".into());
        }
        if let Some(p) = self.patterns.iter().find(|p| !p.timed()) {
            return Some(format!(
                "pattern {:?} lacks the timings its kind needs",
                p.id
            ));
        }
        let mut seen: Vec<(u8, StateId)> = Vec::new();
        for s in &self.states {
            if seen.iter().any(|(p, id)| *p == s.priority || *id == s.id) {
                return Some(format!("state {:?} repeats a priority or an id", s.id));
            }
            seen.push((s.priority, s.id));
            if let Some(why) = self.state_problem(s) {
                return Some(format!("state {:?}: {why}", s.id));
            }
        }
        None
    }

    fn state_problem(&self, s: &LedState) -> Option<&'static str> {
        if s.id == StateId::Developer {
            return if s.color.is_some() || s.pattern.is_some() {
                Some("the developer's state brings its own colour and pattern")
            } else if s.priority <= self.protected_priority {
                Some("it is at or above the protected priority")
            } else {
                None
            };
        }
        let pattern = match (s.color, s.pattern) {
            (Some(_), Some(p)) => p,
            _ => return Some("it needs a colour and a pattern"),
        };
        if self.pattern(pattern).is_none() {
            return Some("its pattern is not listed");
        }
        if (pattern == PatternId::SinglePulse) != s.every_ms.is_some() {
            return Some("every_ms goes with a single pulse, and only with it");
        }
        None
    }
}

impl LedPattern {
    fn timed(&self) -> bool {
        match self.id {
            PatternId::Solid => self.period_ms.is_none() && self.on_ms.is_none(),
            PatternId::Breathing => self.period_ms.is_some() && self.on_ms.is_none(),
            PatternId::SlowBlink | PatternId::FastBlink => {
                matches!((self.period_ms, self.on_ms), (Some(p), Some(on)) if on < p)
            }
            PatternId::SinglePulse => self.period_ms.is_none() && self.on_ms.is_some(),
        }
    }
}
