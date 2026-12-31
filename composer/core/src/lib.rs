//! `blackbird-composer-core`: the composer's decisions, apart from how they are carried out (the
//! Rust crate architecture's core layer). Each module decides one thing the composer spec states
//! (which mode to drive, which keys a press sends, the system combinations, the power menu, the
//! status bar, the splash timeline, the touch marks, the product host's restarts) and is tested on
//! any host; the Smithay adapter (`blackbird-composer-adapters-smithay`) reads the platform and
//! applies them.

pub mod combinations;
pub mod display_policy;
pub mod forward;
pub mod power_menu;
pub mod restart;
pub mod splash_timeline;
pub mod status_bar;
pub mod touch_marks;
