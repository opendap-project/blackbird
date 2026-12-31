//! The kernel's uhid (`linux/uhid.h`): HID devices made from user space. The events are encoded and
//! decoded here as plain bytes, so the devices' logic runs without `/dev/uhid` in tests; [`Device`]
//! reads and writes them on the real descriptor.

use std::{
    ffi::CString,
    io,
    os::fd::{AsRawFd, FromRawFd, OwnedFd, RawFd},
};

// linux/uhid.h: event types, report types, and the packed event's size and field offsets.
const UHID_START: u32 = 2;
const UHID_OPEN: u32 = 4;
const UHID_CLOSE: u32 = 5;
const UHID_GET_REPORT: u32 = 9;
const UHID_GET_REPORT_REPLY: u32 = 10;
const UHID_CREATE2: u32 = 11;
const UHID_INPUT2: u32 = 12;
const UHID_SET_REPORT: u32 = 13;
const UHID_SET_REPORT_REPLY: u32 = 14;
pub const FEATURE_REPORT: u8 = 0;
pub const INPUT_REPORT: u8 = 2;
pub const EVENT_SIZE: usize = 4376;
pub const BUS_USB: u16 = 0x03;
pub const BUS_VIRTUAL: u16 = 0x06;
/// The most report data a request is read for.
const MAX_DATA: usize = 64;

/// One uhid event, as the kernel reads and writes it.
pub type Event = [u8; EVENT_SIZE];

/// What a device needs to be created: its name, bus, USB ids and report descriptor.
#[derive(Debug, Clone, Copy)]
pub struct Identity {
    pub name: &'static str,
    pub bus: u16,
    pub vendor: u32,
    pub product: u32,
    pub descriptor: &'static [u8],
}

/// An event from the kernel, decoded.
#[derive(Debug, PartialEq, Eq)]
pub enum Request<'a> {
    Start,
    Open,
    Close,
    GetReport { id: u32, kind: u8 },
    SetReport { id: u32, kind: u8, data: &'a [u8] },
    Other,
}

fn u32_at(ev: &Event, at: usize) -> u32 {
    u32::from_ne_bytes(ev[at..at + 4].try_into().expect("4 bytes"))
}

/// Decodes an event the kernel sent.
pub fn parse(ev: &Event) -> Request<'_> {
    let id = u32_at(ev, 4);
    match u32_at(ev, 0) {
        UHID_START => Request::Start,
        UHID_OPEN => Request::Open,
        UHID_CLOSE => Request::Close,
        UHID_GET_REPORT => Request::GetReport { id, kind: ev[9] },
        UHID_SET_REPORT => {
            let size = u16::from_ne_bytes([ev[10], ev[11]]) as usize;
            Request::SetReport {
                id,
                kind: ev[9],
                data: &ev[12..12 + size.min(MAX_DATA)],
            }
        }
        _ => Request::Other,
    }
}

fn event(kind: u32) -> Box<Event> {
    let mut ev = Box::new([0u8; EVENT_SIZE]);
    ev[0..4].copy_from_slice(&kind.to_ne_bytes());
    ev
}

/// Creates a device (`UHID_CREATE2`).
pub fn create(d: &Identity) -> Box<Event> {
    let mut ev = event(UHID_CREATE2);
    ev[4..4 + d.name.len()].copy_from_slice(d.name.as_bytes());
    ev[260..262].copy_from_slice(&(d.descriptor.len() as u16).to_ne_bytes());
    ev[262..264].copy_from_slice(&d.bus.to_ne_bytes());
    ev[264..268].copy_from_slice(&d.vendor.to_ne_bytes());
    ev[268..272].copy_from_slice(&d.product.to_ne_bytes());
    ev[280..280 + d.descriptor.len()].copy_from_slice(d.descriptor);
    ev
}

/// Answers a get-report request with `data`.
pub fn get_reply(id: u32, data: &[u8]) -> Box<Event> {
    let mut ev = event(UHID_GET_REPORT_REPLY);
    ev[4..8].copy_from_slice(&id.to_ne_bytes());
    ev[10..12].copy_from_slice(&(data.len() as u16).to_ne_bytes());
    ev[12..12 + data.len()].copy_from_slice(data);
    ev
}

/// Acknowledges a set-report request.
pub fn set_reply(id: u32) -> Box<Event> {
    let mut ev = event(UHID_SET_REPORT_REPLY);
    ev[4..8].copy_from_slice(&id.to_ne_bytes());
    ev
}

/// An input report.
pub fn input(data: &[u8]) -> Box<Event> {
    let mut ev = event(UHID_INPUT2);
    ev[4..6].copy_from_slice(&(data.len() as u16).to_ne_bytes());
    ev[6..6 + data.len()].copy_from_slice(data);
    ev
}

/// A uhid device: its descriptor on `/dev/uhid`.
pub struct Device(OwnedFd);

impl Device {
    pub fn create(d: &Identity) -> io::Result<Self> {
        let path = CString::new("/dev/uhid").expect("no NUL");
        // SAFETY: a valid C string; the returned descriptor is owned below.
        let raw = unsafe { libc::open(path.as_ptr(), libc::O_RDWR | libc::O_CLOEXEC) };
        if raw < 0 {
            return Err(io::Error::last_os_error());
        }
        // SAFETY: `raw` is a fresh descriptor nothing else owns.
        let dev = Device(unsafe { OwnedFd::from_raw_fd(raw) });
        dev.write(&create(d))?;
        Ok(dev)
    }

    pub fn write(&self, ev: &Event) -> io::Result<()> {
        // SAFETY: writes the whole buffer from a valid pointer to an owned descriptor.
        let n = unsafe { libc::write(self.0.as_raw_fd(), ev.as_ptr().cast(), EVENT_SIZE) };
        if n < 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(())
    }

    pub fn read(&self) -> io::Result<Box<Event>> {
        let mut ev = Box::new([0u8; EVENT_SIZE]);
        // SAFETY: reads at most the buffer's size into it.
        let n = unsafe { libc::read(self.0.as_raw_fd(), ev.as_mut_ptr().cast(), EVENT_SIZE) };
        if n < 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(ev)
    }
}

impl AsRawFd for Device {
    fn as_raw_fd(&self) -> RawFd {
        self.0.as_raw_fd()
    }
}

#[cfg(test)]
pub(crate) mod kernel {
    //! Events as the kernel sends them, for tests.
    use super::*;

    pub fn simple(kind: u32) -> Box<Event> {
        event(kind)
    }

    pub fn open() -> Box<Event> {
        event(UHID_OPEN)
    }

    pub fn get_report(id: u32, kind: u8) -> Box<Event> {
        let mut ev = event(UHID_GET_REPORT);
        ev[4..8].copy_from_slice(&id.to_ne_bytes());
        ev[9] = kind;
        ev
    }

    pub fn set_report(id: u32, kind: u8, data: &[u8]) -> Box<Event> {
        let mut ev = event(UHID_SET_REPORT);
        ev[4..8].copy_from_slice(&id.to_ne_bytes());
        ev[9] = kind;
        ev[10..12].copy_from_slice(&(data.len() as u16).to_ne_bytes());
        ev[12..12 + data.len()].copy_from_slice(data);
        ev
    }

    /// The kind and the report data of an event this program writes.
    pub fn reply(ev: &Event) -> (u32, u32, Vec<u8>) {
        let kind = u32_at(ev, 0);
        let id = u32_at(ev, 4);
        let data = match kind {
            UHID_GET_REPORT_REPLY => {
                ev[12..12 + u16::from_ne_bytes([ev[10], ev[11]]) as usize].to_vec()
            }
            UHID_INPUT2 => ev[6..6 + u16::from_ne_bytes([ev[4], ev[5]]) as usize].to_vec(),
            _ => Vec::new(),
        };
        (kind, id, data)
    }

    pub const GET_REPLY: u32 = UHID_GET_REPORT_REPLY;
    pub const SET_REPLY: u32 = UHID_SET_REPORT_REPLY;
    pub const INPUT: u32 = UHID_INPUT2;
    pub const START: u32 = UHID_START;
    pub const CLOSE: u32 = UHID_CLOSE;
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn create_places_the_identity_at_the_kernel_s_offsets() {
        let d = Identity {
            name: "dev",
            bus: BUS_USB,
            vendor: 0x27b8,
            product: 0x01ed,
            descriptor: &[1, 2, 3],
        };
        let ev = create(&d);
        assert_eq!(u32_at(&ev, 0), UHID_CREATE2);
        assert_eq!(&ev[4..8], b"dev\0");
        assert_eq!(u16::from_ne_bytes([ev[260], ev[261]]), 3);
        assert_eq!(u16::from_ne_bytes([ev[262], ev[263]]), BUS_USB);
        assert_eq!(u32_at(&ev, 264), 0x27b8);
        assert_eq!(u32_at(&ev, 268), 0x01ed);
        assert_eq!(&ev[280..283], &[1, 2, 3]);
    }

    #[test]
    fn requests_decode() {
        assert_eq!(parse(&kernel::open()), Request::Open);
        assert_eq!(parse(&kernel::simple(UHID_START)), Request::Start);
        assert_eq!(
            parse(&kernel::get_report(7, FEATURE_REPORT)),
            Request::GetReport {
                id: 7,
                kind: FEATURE_REPORT
            }
        );
        assert_eq!(
            parse(&kernel::set_report(8, FEATURE_REPORT, &[1, 2])),
            Request::SetReport {
                id: 8,
                kind: FEATURE_REPORT,
                data: &[1, 2]
            }
        );
        assert_eq!(parse(&kernel::simple(99)), Request::Other);
    }

    #[test]
    fn a_set_report_reads_at_most_64_bytes() {
        let mut ev = kernel::set_report(1, 0, &[]);
        ev[10..12].copy_from_slice(&1000u16.to_ne_bytes());
        let Request::SetReport { data, .. } = parse(&ev) else {
            panic!()
        };
        assert_eq!(data.len(), 64);
    }

    #[test]
    fn replies_round_trip() {
        assert_eq!(
            kernel::reply(&get_reply(3, &[9, 8])),
            (UHID_GET_REPORT_REPLY, 3, vec![9, 8])
        );
        assert_eq!(
            kernel::reply(&set_reply(4)),
            (UHID_SET_REPORT_REPLY, 4, vec![])
        );
        assert_eq!(kernel::reply(&input(&[1, 2, 3])).2, vec![1, 2, 3]);
    }
}
