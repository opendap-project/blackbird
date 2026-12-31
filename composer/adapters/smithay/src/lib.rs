//! `blackbird-composer-adapters-smithay`: the composer on Linux (the Rust crate architecture's
//! adapters layer): the display through DRM/KMS, GBM and GLES, input through libinput, on a logind
//! session, with Smithay; the system layers drawn by Slint's software renderer; the power service's
//! socket. It reads the platform, arms the timers and applies what the core
//! (`blackbird-composer-core`) decides. Linux only: on other hosts the crate is empty.

#[cfg(target_os = "linux")]
mod linux;

#[cfg(target_os = "linux")]
pub use linux::{Args, main};
