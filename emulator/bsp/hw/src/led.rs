//! The status LED: a ThingM blink(1) (USB 27b8:01ed, firmware 1, one RGB LED), which `hid-led`
//! drives as three LED class devices (`thingm0:red`, `:green`, `:blue`).

use crate::uhid::{self, Event, Identity, Request};

/// Feature report 1, eight bytes.
const DESCRIPTOR: &[u8] = &[
    0x06, 0x00, 0xFF, // Usage Page (vendor)
    0x09, 0x01, // Usage (1)
    0xA1, 0x01, // Collection (Application)
    0x15, 0x00, 0x26, 0xFF, 0x00, // Logical 0..255
    0x75, 0x08, 0x95, 0x08, // 8 × 8 bits
    0x85, 0x01, // Report ID 1
    0x09, 0x00, 0xB2, 0x02, 0x01, // Feature (Data, Var, Abs, Buffered)
    0xC0,
];

pub const IDENTITY: Identity = Identity {
    name: "ThingM blink(1)",
    bus: uhid::BUS_USB,
    vendor: 0x27b8,
    product: 0x01ed,
    descriptor: DESCRIPTOR,
};

/// hid-led asks the firmware version: '1', one RGB LED.
const VERSION: &[u8] = &[1, b'v', 0, b'1', b'0', 0, 0, 0, 0];

/// The LED's colour, as the guest last set it.
#[derive(Debug, Default)]
pub struct Led {
    pub rgb: [u8; 3],
}

impl Led {
    /// Answers a request; the colour when it changed.
    pub fn handle(&mut self, req: &Request) -> (Option<Box<Event>>, Option<[u8; 3]>) {
        match *req {
            Request::GetReport { id, .. } => (Some(uhid::get_reply(id, VERSION)), None),
            Request::SetReport { id, data, .. } => {
                // 'c': fade to a colour (r, g, b, fade time, LED); 'n': set it now.
                let mut changed = None;
                if data.len() >= 5 && data[0] == 1 && (data[1] == b'c' || data[1] == b'n') {
                    let rgb = [data[2], data[3], data[4]];
                    if rgb != self.rgb {
                        self.rgb = rgb;
                        changed = Some(rgb);
                    }
                }
                (Some(uhid::set_reply(id)), changed)
            }
            _ => (None, None),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::uhid::{kernel, parse};

    #[test]
    fn answers_the_firmware_version() {
        let mut led = Led::default();
        let (reply, changed) = led.handle(&parse(&kernel::get_report(5, 0)));
        assert_eq!(
            kernel::reply(&reply.unwrap()),
            (kernel::GET_REPLY, 5, VERSION.to_vec())
        );
        assert_eq!(changed, None);
    }

    #[test]
    fn a_colour_is_reported_once() {
        let mut led = Led::default();
        for cmd in *b"cn" {
            let ev = kernel::set_report(6, 0, &[1, cmd, 255, 96, 0, 0, 0, 0]);
            let (reply, changed) = led.handle(&parse(&ev));
            assert_eq!(kernel::reply(&reply.unwrap()).0, kernel::SET_REPLY);
            assert_eq!(changed, (cmd == b'c').then_some([255, 96, 0]));
        }
        assert_eq!(led.rgb, [255, 96, 0]);
    }

    #[test]
    fn other_reports_are_acknowledged_and_ignored() {
        let mut led = Led::default();
        for data in [
            &[1u8, b'x', 1, 2, 3][..],
            &[2, b'c', 1, 2, 3],
            &[1, b'c', 1],
        ] {
            let (reply, changed) = led.handle(&parse(&kernel::set_report(1, 0, data)));
            assert!(reply.is_some());
            assert_eq!(changed, None, "{data:?}");
        }
        assert_eq!(led.handle(&parse(&kernel::open())).0.map(|_| ()), None);
    }
}
