//! The virtual board's faceplate hardware, inside the guest: what QEMU does not emulate, made as
//! HID devices through the kernel's uhid, so the guest's own drivers expose them as on real
//! hardware and Blackbird OS reads them through the same interfaces (system hardware-support
//! spec §4):
//!
//! - **The status LED**, an RGB LED: a ThingM blink(1) (USB 27b8:01ed), which `hid-led` drives
//!   as three LED class devices, `thingm0:red`, `thingm0:green`, `thingm0:blue`. Whatever the
//!   guest writes to them is mirrored to `/run/blackbird/emulator/led` (`r g b`, 0–255) for the host,
//!   and each change is also written as `led r g b` to the FIFO `/run/blackbird/emulator/events`
//!   when a reader holds it open (the simulator window, which so follows it with no polling).
//! - **The ambient light sensor**: a HID sensor hub with an ambient light sensor, which
//!   `hid-sensor-hub` and `hid-sensor-als` expose as an IIO device (`in_illuminance_raw`, lux).
//!   The host sets its reading by writing `als <lux>` to the FIFO `/run/blackbird/emulator/hw`; the
//!   current value is in `/run/blackbird/emulator/als`. It starts at the light last set, kept across
//!   reboots in `/var/lib/blackbird/emulator/settings` (the board's `emulator-settings`), else 120 lx.
//!
//! - **The microphone's privacy light**, which the hardware ties to the microphone's power
//!   (BRD-027): on the virtual board, the microphone is live while a capture stream runs. procfs
//!   gives no notice of that, so while a capture device exists its state is read once a second
//!   (the virtual board's own cost, not the product's), published in `/run/blackbird/emulator/mic`
//!   (`0` or `1`) and as `mic 0|1` on the events FIFO.
//!
//! One thread, blocked in poll(2) on the two uhid descriptors and the command FIFO: no wakeups
//! while nothing changes, but the microphone's check. The devices' logic (`led`, `als`) answers
//! decoded uhid events (`uhid`) with no I/O of its own; `ipc` is what the host sees; `board` runs
//! them.

pub mod als;
pub mod board;
pub mod ipc;
pub mod led;
pub mod uhid;
