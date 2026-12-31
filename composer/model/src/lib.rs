//! `blackbird-composer-model`: the composer's domain model (the Rust crate architecture's inner
//! layer): the developer activities it can start, as data, and the design tokens it draws with
//! itself. No I/O, no platform code; the core's decisions and the adapters build on it.

pub mod activities;
pub mod tokens;
