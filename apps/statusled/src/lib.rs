//! The status LED (T1 controls spec §2): of every state that applies, it shows the one with the
//! highest priority, in the IEC 60073 colour and pattern the spec gives it, on whatever LED the
//! device description names (`indicators`, role `status`), RGB or one colour.
//!
//! Where each state comes from:
//! - The battery and the charger: the kernel's `power_supply` class, followed through its
//!   uevents.
//! - Booting: from the start until the composer's first frame (`/run/blackbird/composer/ui-ready`).
//! - What other services know (a fault, an update, recovery, eject first, pairing, activity): a
//!   file each in `/run/blackbird/statusled/requests/`, present while the state lasts. A developer takes the LED
//!   below priority 5 with `/run/blackbird/statusled/requests/developer` (`r g b [pattern]`, §2.2 rule 1). These
//!   files stand in for the `cc.opendap.Blackbird.Hw.Led` interface until the bus has it.
//!
//! No wakeups while nothing changes: uevents and inotify wake it, and a pattern's timer runs only
//! while a blinking or breathing state shows.

pub mod inputs;
pub mod leds;
pub mod model;
pub mod table;

#[cfg(target_os = "linux")]
pub mod linux;
