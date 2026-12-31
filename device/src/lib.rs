//! The OpenDAP device description (`opendap.device-description/v1`, hardware support spec §3):
//! what devicetree does not say about a device, as data. Only the sections the composer and the
//! product host read so far are modelled: identity, display, touch, controls, presses, indicators,
//! the status LED and sensors.
//!
//! Nothing here knows a board. Surfaces see control **roles**, never Linux key codes, and
//! physical sizes, never a fixed resolution (hardware support spec §9).

use serde::Deserialize;

pub mod locate;
pub mod status_led;

pub use status_led::{ColorFamily, LedPattern, LedState, PatternId, StateId, StatusLed};

pub const SCHEMA: &str = blackbird_bus_model::DEVICE_DESCRIPTION_SCHEMA;

#[derive(Debug, Clone, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Description {
    pub schema: String,
    pub identity: Identity,
    pub display: Option<Display>,
    /// The touch panel over the display, if there is one.
    pub touch: Option<Touch>,
    #[serde(default)]
    pub controls: Vec<Control>,
    /// The press durations of the controls, where the device states them (RFC 0024); without
    /// them the OS keeps its own.
    pub presses: Option<Presses>,
    /// Lights that say something: the status LED, by role.
    #[serde(default)]
    pub indicators: Vec<Indicator>,
    /// How the status LED shows each state, where the device states it (RFC 0024); without it the
    /// status LED app keeps its own.
    pub status_led: Option<StatusLed>,
    /// Sensors, by kind, and where Linux exposes them.
    #[serde(default)]
    pub sensors: Vec<Sensor>,
}

/// A light that says something (T1 controls spec §2), and the Linux LED class devices that drive
/// it: `<linux>:red`, `<linux>:green`, `<linux>:blue` for an RGB one, `<linux>` alone for one
/// colour.
#[derive(Debug, Clone, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Indicator {
    pub role: IndicatorRole,
    pub colors: IndicatorColors,
    /// The LED class name, or its prefix for an RGB LED; a trailing `*` stands for the number a
    /// driver gives its devices (`thingm*`).
    pub linux: String,
    /// The RGB value of each colour family on this LED, where it differs from the OS's (an RGB
    /// LED only); a family left out keeps the OS's value.
    pub rgb: Option<IndicatorRgb>,
}

/// An RGB LED's value for each IEC 60073 colour family (RFC 0024): it depends on the LED part.
#[derive(Debug, Clone, Copy, Default, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct IndicatorRgb {
    pub red: Option<[u8; 3]>,
    pub amber: Option<[u8; 3]>,
    pub green: Option<[u8; 3]>,
    pub blue: Option<[u8; 3]>,
    pub white: Option<[u8; 3]>,
}

impl IndicatorRgb {
    pub fn get(&self, family: ColorFamily) -> Option<[u8; 3]> {
        match family {
            ColorFamily::Red => self.red,
            ColorFamily::Amber => self.amber,
            ColorFamily::Green => self.green,
            ColorFamily::Blue => self.blue,
            ColorFamily::White => self.white,
        }
    }
}

/// How long a control is held to make a long press or a hold, and the window of a double press,
/// in milliseconds (T1 controls spec §1.1, §1.3).
#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct Presses {
    pub long_ms: u64,
    pub hold_ms: u64,
    pub double_ms: u64,
}

#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub enum IndicatorRole {
    /// The status LED (T1 controls spec §2.2). The microphone's privacy light is hardware-tied
    /// and never described here (BRD-027).
    Status,
}

#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub enum IndicatorColors {
    Rgb,
    Mono,
}

/// A sensor and the IIO device that exposes it.
#[derive(Debug, Clone, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Sensor {
    pub kind: SensorKind,
    /// The IIO device's `name`.
    pub iio: String,
}

#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub enum SensorKind {
    /// Illuminance in lux (`in_illuminance_*`).
    AmbientLight,
}

/// A touch panel: how finely it reports a contact, and how many contacts at once.
#[derive(Debug, Clone, Copy, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Touch {
    /// Distinct positions it reports across the display's width and height.
    pub resolution_x: u32,
    pub resolution_y: u32,
    /// Contacts it tracks at once.
    pub contacts: u32,
}

#[derive(Debug, Clone, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Identity {
    pub kind: Kind,
    pub id: String,
    pub name: String,
    pub version: u32,
}

#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub enum Kind {
    Board,
    Component,
    Faceplate,
    Hat,
}

#[derive(Debug, Clone, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Display {
    pub width_px: u32,
    pub height_px: u32,
    pub width_mm: f32,
    pub height_mm: f32,
    pub shape: Shape,
    pub technology: Technology,
    pub distance: DistanceClass,
}

#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub enum Shape {
    Rectangle,
    Rounded,
    Round,
}

#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub enum Technology {
    Lcd,
    Oled,
    EPaper,
    Monochrome,
}

#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub enum DistanceClass {
    Handheld,
    Desk,
}

impl DistanceClass {
    /// Typical reading distance in centimetres (design system §18.2).
    pub fn reading_cm(self) -> f32 {
        match self {
            DistanceClass::Handheld => 35.0,
            DistanceClass::Desk => 60.0,
        }
    }
}

/// The design pixel: 0.153 mm seen from 35 cm (design system §18.2, DS-022).
pub const DESIGN_PX_MM: f32 = 0.153;

impl Display {
    pub fn px_per_mm(&self) -> f32 {
        self.width_px as f32 / self.width_mm
    }

    /// Physical pixels per design pixel: (px/mm × 0.153) × (distance / 35 cm).
    pub fn scale(&self) -> f32 {
        self.px_per_mm() * DESIGN_PX_MM * (self.distance.reading_cm() / 35.0)
    }

    pub fn mm_to_px(&self, mm: f32) -> f32 {
        mm * self.px_per_mm()
    }

    /// Pixels per inch, for people.
    pub fn ppi(&self) -> f32 {
        self.px_per_mm() * 25.4
    }

    /// The physical size of one design pixel on this display, in mm.
    pub fn design_px_mm(&self) -> f32 {
        self.scale() / self.px_per_mm()
    }
}

impl Touch {
    /// The smallest step the panel reports, in mm, across a display of `display`.
    pub fn step_mm(&self, display: &Display) -> (f32, f32) {
        (
            display.width_mm / self.resolution_x as f32,
            display.height_mm / self.resolution_y as f32,
        )
    }
}

#[derive(Debug, Clone, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Control {
    pub role: Role,
    pub kind: ControlKind,
    /// The Linux input code its driver produces, by name (`KEY_VOLUMEUP`).
    pub code: String,
    pub edge: Edge,
    /// Centre of the control along its edge, from the top (or start) of the display's visible area.
    pub offset_mm: f32,
    pub length_mm: f32,
}

/// What a control means. The UI and capabilities act on roles only: the vocabulary both the device
/// and the host share (RFC 0020).
pub use blackbird_bus_model::Role;

#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub enum ControlKind {
    Button,
    RockerHalf,
    Dial,
    Slider,
    Switch,
}

/// The physical edge of the enclosure a control sits on, as the listener holds the device.
#[derive(Debug, Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub enum Edge {
    Left,
    Right,
    Top,
    Bottom,
}

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("not a device description: {0}")]
    Parse(#[from] toml::de::Error),
    #[error("unsupported schema {found:?}, expected {SCHEMA:?}")]
    Schema { found: String },
    #[error("two controls claim the code {0}")]
    DuplicateCode(String),
    #[error("presses: a hold ({hold_ms} ms) is not longer than a long press ({long_ms} ms)")]
    Presses { long_ms: u64, hold_ms: u64 },
    #[error("status_led: {0}")]
    StatusLed(String),
    #[error("indicators: an RGB value on a one-colour LED")]
    MonoRgb,
}

impl Description {
    pub fn parse(text: &str) -> Result<Self, Error> {
        let d: Description = toml::from_str(text)?;
        if d.schema != SCHEMA {
            return Err(Error::Schema { found: d.schema });
        }
        let mut codes: Vec<&str> = d.controls.iter().map(|c| c.code.as_str()).collect();
        codes.sort_unstable();
        if let Some(w) = codes.windows(2).find(|w| w[0] == w[1]) {
            return Err(Error::DuplicateCode(w[0].to_string()));
        }
        if let Some(p) = d.presses.filter(|p| p.hold_ms <= p.long_ms) {
            return Err(Error::Presses {
                long_ms: p.long_ms,
                hold_ms: p.hold_ms,
            });
        }
        if let Some(why) = d.status_led.as_ref().and_then(StatusLed::problem) {
            return Err(Error::StatusLed(why));
        }
        if d.indicators
            .iter()
            .any(|i| i.colors == IndicatorColors::Mono && i.rgb.is_some())
        {
            return Err(Error::MonoRgb);
        }
        Ok(d)
    }

    /// The role a Linux input code stands for on this device, if any.
    pub fn role_of(&self, code: &str) -> Option<Role> {
        self.controls
            .iter()
            .find(|c| c.code == code)
            .map(|c| c.role)
    }

    pub fn control(&self, role: Role) -> Option<&Control> {
        self.controls.iter().find(|c| c.role == role)
    }

    pub fn indicator(&self, role: IndicatorRole) -> Option<&Indicator> {
        self.indicators.iter().find(|i| i.role == role)
    }

    pub fn sensor(&self, kind: SensorKind) -> Option<&Sensor> {
        self.sensors.iter().find(|s| s.kind == kind)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const VIRTUAL_T1: &str = include_str!("../fixtures/virtual-t1.toml");
    const NO_DISPLAY: &str = include_str!("../fixtures/no-display.toml");

    #[test]
    fn virtual_t1_calibrates_from_its_hardware() {
        let d = Description::parse(VIRTUAL_T1).unwrap();
        let display = d.display.unwrap();
        // 320 px across 48.96 mm: 166 ppi, one design pixel to a physical pixel.
        assert!((display.ppi() - 166.0).abs() < 0.5);
        assert!((display.scale() - 1.0).abs() < 0.01);
        assert!((display.design_px_mm() - DESIGN_PX_MM).abs() < 0.002);
        let touch = d.touch.unwrap();
        assert_eq!(touch.contacts, 10);
        let (sx, _) = touch.step_mm(&display);
        assert!(sx < 0.002);
    }

    #[test]
    fn virtual_t1_maps_codes_to_roles() {
        let d = Description::parse(VIRTUAL_T1).unwrap();
        assert_eq!(d.role_of("KEY_PLAYPAUSE"), Some(Role::Action));
        assert_eq!(d.role_of("KEY_VOLUMEUP"), Some(Role::VolumeUp));
        assert_eq!(d.role_of("KEY_VOLUMEDOWN"), Some(Role::VolumeDown));
        assert_eq!(d.role_of("KEY_POWER"), Some(Role::Main));
        assert_eq!(d.role_of("KEY_A"), None);
    }

    #[test]
    fn virtual_t1_is_one_design_pixel_per_pixel() {
        let d = Description::parse(VIRTUAL_T1).unwrap();
        let s = d.display.unwrap().scale();
        assert!((s - 1.0).abs() < 0.01, "scale {s}");
    }

    #[test]
    fn virtual_t1_describes_its_status_led_and_light_sensor() {
        let d = Description::parse(VIRTUAL_T1).unwrap();
        let led = d.indicator(IndicatorRole::Status).unwrap();
        assert_eq!(
            (led.colors, led.linux.as_str()),
            (IndicatorColors::Rgb, "thingm*")
        );
        assert_eq!(d.sensor(SensorKind::AmbientLight).unwrap().iio, "als");
    }

    #[test]
    fn virtual_t1_states_its_presses_and_status_led() {
        let d = Description::parse(VIRTUAL_T1).unwrap();
        assert_eq!(
            d.presses,
            Some(Presses {
                long_ms: 500,
                hold_ms: 2000,
                double_ms: 300
            })
        );
        let led = d.status_led.unwrap();
        assert_eq!(
            (led.battery_low_percent, led.battery_critical_percent),
            (15, 5)
        );
        assert_eq!(led.protected_priority, 5);
        let order: Vec<StateId> = led.states.iter().map(|s| s.id).collect();
        assert_eq!(order.first(), Some(&StateId::Fault));
        assert_eq!(order.last(), Some(&StateId::Developer));
        let pulse = led.pattern(PatternId::SinglePulse).unwrap();
        assert_eq!(pulse.on_ms, Some(100));
    }

    #[test]
    fn without_the_sections_the_os_keeps_its_own() {
        let d = Description::parse(NO_DISPLAY).unwrap();
        assert_eq!((d.presses, d.status_led), (None, None));
        assert!(d.indicators.iter().all(|i| i.rgb.is_none()));
    }

    #[test]
    fn an_indicator_may_state_its_rgb_values() {
        let text = VIRTUAL_T1.replace(
            "linux = \"thingm*\"",
            "linux = \"thingm*\"\nrgb = { amber = [255, 120, 0] }",
        );
        let d = Description::parse(&text).unwrap();
        let rgb = d.indicator(IndicatorRole::Status).unwrap().rgb.unwrap();
        assert_eq!(rgb.get(ColorFamily::Amber), Some([255, 120, 0]));
        assert_eq!(rgb.get(ColorFamily::Red), None);
        let mono = text.replace("colors = \"rgb\"", "colors = \"mono\"");
        assert!(matches!(Description::parse(&mono), Err(Error::MonoRgb)));
    }

    #[test]
    fn rejects_inconsistent_presses_and_status_led() {
        let p = VIRTUAL_T1.replace("hold_ms = 2000", "hold_ms = 400");
        assert!(matches!(Description::parse(&p), Err(Error::Presses { .. })));
        for (from, to) in [
            (
                "battery_critical_percent = 5",
                "battery_critical_percent = 15",
            ),
            ("priority = 12", "priority = 4"),
            ("priority = 2\n", "priority = 1\n"),
            ("every_ms = 3000\n", ""),
            ("on_ms = 125\n", "on_ms = 250\n"),
        ] {
            assert!(VIRTUAL_T1.contains(from), "{from}");
            let bad = VIRTUAL_T1.replacen(from, to, 1);
            assert!(
                matches!(Description::parse(&bad), Err(Error::StatusLed(_))),
                "{from} -> {to}"
            );
        }
    }

    #[test]
    fn a_board_without_display_is_valid() {
        let d = Description::parse(NO_DISPLAY).unwrap();
        assert!(d.display.is_none());
        assert_eq!(d.role_of("KEY_PLAYPAUSE"), Some(Role::Action));
    }

    #[test]
    fn rejects_other_schemas_and_duplicate_codes() {
        let other = VIRTUAL_T1.replace(SCHEMA, "opendap.device-description/v9");
        assert!(matches!(
            Description::parse(&other),
            Err(Error::Schema { .. })
        ));
        let dup = VIRTUAL_T1.replace("KEY_VOLUMEDOWN", "KEY_VOLUMEUP");
        assert!(matches!(
            Description::parse(&dup),
            Err(Error::DuplicateCode(_))
        ));
    }

    /// Every fixture, generated from an emulator model or written by hand, is a valid
    /// opendap.device-description/v1 document (schema, every key known, codes unique), and no two
    /// describe the same device.
    #[test]
    fn every_fixture_conforms_to_the_schema() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("fixtures");
        let mut ids = Vec::new();
        for entry in std::fs::read_dir(&dir).unwrap() {
            let path = entry.unwrap().path();
            if path.extension().and_then(|e| e.to_str()) != Some("toml") {
                continue;
            }
            let text = std::fs::read_to_string(&path).unwrap();
            let d = Description::parse(&text).unwrap_or_else(|e| panic!("{}: {e}", path.display()));
            assert_eq!(d.schema, SCHEMA, "{}", path.display());
            assert!(
                !ids.contains(&d.identity.id),
                "{}: id {} twice",
                path.display(),
                d.identity.id
            );
            ids.push(d.identity.id);
        }
        assert!(ids.len() >= 2, "fixtures: {ids:?}");
    }
}
