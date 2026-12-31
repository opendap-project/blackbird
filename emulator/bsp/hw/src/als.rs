//! The ambient light sensor: a HID sensor hub with one ambient light sensor (HID Usage Tables,
//! Sensors page 0x20), which `hid-sensor-hub` and `hid-sensor-als` expose as an IIO device
//! (`in_illuminance_raw`, lux).

use crate::uhid::{self, Event, Identity, Request};

/// Report 1: features reporting state, power state and report interval; input illuminance in lux.
const DESCRIPTOR: &[u8] = &[
    0x05, 0x20, // Usage Page (Sensors)
    0x09, 0x41, // Usage (Ambient Light)
    0xA1, 0x00, // Collection (Physical)
    0x85, 0x01, // Report ID 1
    0x0A, 0x16, 0x03, 0x15, 0x00, 0x25, 0x05, 0x75, 0x08, 0x95, 0x01, 0xB1,
    0x02, // Reporting state
    0x0A, 0x19, 0x03, 0x15, 0x00, 0x25, 0x05, 0x75, 0x08, 0x95, 0x01, 0xB1,
    0x02, // Power state
    0x0A, 0x0E, 0x03, 0x15, 0x00, 0x27, 0xFF, 0xFF, 0xFF, 0xFF, 0x75, 0x20, 0x95, 0x01, 0xB1,
    0x02, // Report interval
    0x0A, 0xD1, 0x04, 0x15, 0x00, 0x27, 0xFF, 0xFF, 0xFF, 0x7F, 0x75, 0x20, 0x95, 0x01, 0x81,
    0x02, // Illuminance
    0xC0,
];

pub const IDENTITY: Identity = Identity {
    name: "OpenDAP virtual ambient light",
    bus: uhid::BUS_VIRTUAL,
    vendor: 0x1209,
    product: 0x0da1,
    descriptor: DESCRIPTOR,
};

/// The light before anything sets it, in lux.
pub const DEFAULT_LUX: u32 = 120;

/// The sensor: its reading and its features, as the driver last set them.
#[derive(Debug)]
pub struct Als {
    /// A reader has the device open: readings are sent as they change.
    pub open: bool,
    pub lux: u32,
    reporting: u8,
    power: u8,
    interval: u32,
}

impl Als {
    pub fn new(lux: u32) -> Self {
        Als {
            open: false,
            lux,
            reporting: 0,
            power: 0,
            interval: 0,
        }
    }

    fn feature(&self) -> [u8; 7] {
        let i = self.interval.to_le_bytes();
        [1, self.reporting, self.power, i[0], i[1], i[2], i[3]]
    }

    fn reading(&self) -> [u8; 5] {
        let l = self.lux.to_le_bytes();
        [1, l[0], l[1], l[2], l[3]]
    }

    /// Answers a request.
    pub fn handle(&mut self, req: &Request) -> Option<Box<Event>> {
        match *req {
            Request::Open => {
                self.open = true;
                Some(uhid::input(&self.reading()))
            }
            Request::Close => {
                self.open = false;
                None
            }
            Request::GetReport { id, kind } => Some(match kind {
                uhid::FEATURE_REPORT => uhid::get_reply(id, &self.feature()),
                uhid::INPUT_REPORT => uhid::get_reply(id, &self.reading()),
                _ => uhid::get_reply(id, &[1]),
            }),
            Request::SetReport { id, kind, data } => {
                if kind == uhid::FEATURE_REPORT && data.len() >= 7 && data[0] == 1 {
                    self.reporting = data[1];
                    self.power = data[2];
                    self.interval = u32::from_le_bytes([data[3], data[4], data[5], data[6]]);
                }
                Some(uhid::set_reply(id))
            }
            Request::Start | Request::Other => None,
        }
    }

    /// Sets the light, in lux, clamped to what the report carries; the input report for an open
    /// reader.
    pub fn set(&mut self, lux: f64) -> Option<Box<Event>> {
        self.lux = lux.clamp(0.0, i32::MAX as f64).round() as u32;
        self.open.then(|| uhid::input(&self.reading()))
    }
}

/// A command from the host: `als <lux>`.
pub fn command(line: &str) -> Option<f64> {
    let mut words = line.split_whitespace();
    match (
        words.next(),
        words.next().and_then(|v| v.parse::<f64>().ok()),
    ) {
        (Some("als"), Some(lux)) => Some(lux),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::uhid::{FEATURE_REPORT, INPUT_REPORT, kernel, parse};

    fn reply(e: Option<Box<Event>>) -> (u32, u32, Vec<u8>) {
        kernel::reply(&e.expect("a reply"))
    }

    #[test]
    fn opening_sends_the_reading_and_setting_sends_it_while_open() {
        let mut als = Als::new(DEFAULT_LUX);
        assert!(als.set(500.0).is_none(), "nobody reads");
        let (kind, _, data) = reply(als.handle(&parse(&kernel::open())));
        assert_eq!((kind, data), (kernel::INPUT, vec![1, 0xf4, 1, 0, 0]));
        assert_eq!(reply(als.set(1.6)).2, vec![1, 2, 0, 0, 0]);
        assert!(als.handle(&parse(&kernel::simple(kernel::CLOSE))).is_none());
        assert!(!als.open);
    }

    #[test]
    fn features_are_kept_and_reported() {
        let mut als = Als::new(0);
        let set = kernel::set_report(2, FEATURE_REPORT, &[1, 2, 3, 0x10, 0x27, 0, 0]);
        assert_eq!(reply(als.handle(&parse(&set))).0, kernel::SET_REPLY);
        let got = reply(als.handle(&parse(&kernel::get_report(3, FEATURE_REPORT))));
        assert_eq!(got, (kernel::GET_REPLY, 3, vec![1, 2, 3, 0x10, 0x27, 0, 0]));
        let reading = reply(als.handle(&parse(&kernel::get_report(4, INPUT_REPORT))));
        assert_eq!(reading.2, vec![1, 0, 0, 0, 0]);
        assert_eq!(
            reply(als.handle(&parse(&kernel::get_report(5, 1)))).2,
            vec![1]
        );
        assert!(als.handle(&parse(&kernel::simple(kernel::START))).is_none());
    }

    #[test]
    fn the_light_is_clamped() {
        let mut als = Als::new(0);
        als.set(-5.0);
        assert_eq!(als.lux, 0);
        als.set(1e12);
        assert_eq!(als.lux, i32::MAX as u32);
    }

    #[test]
    fn commands_parse() {
        assert_eq!(command("als 300"), Some(300.0));
        assert_eq!(command("als 2.5 extra"), Some(2.5));
        assert_eq!(command("als x"), None);
        assert_eq!(command("led 1 2 3"), None);
    }
}
