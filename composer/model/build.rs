// The tokens the compositor draws with itself come from Blackbird UI's published outputs (its
// export/), found in this checkout's ui/ (blackbird-ui-build), never its sources, as Rust constants.
use std::path::PathBuf;

/// The tokens src/tokens.rs takes from export/css/tokens.css: colours as 8-bit sRGB, durations in ms.
const COLOURS: &[&str] = &["bg", "color-graphite-950"];
const DURATIONS: &[&str] = &["motion-duration-fast", "motion-duration-standard"];

fn main() {
    let ui = blackbird_ui_build::published(
        &["export"],
        "run the generators in ui/ (tokens/generate.py, icons/icons.py)",
    )
    .unwrap_or_else(|e| panic!("{e}"));
    let out = PathBuf::from(std::env::var("OUT_DIR").unwrap());
    blackbird_ui_build::tokens::write_rust_constants(
        &ui.join("export/css/tokens.css"),
        COLOURS,
        DURATIONS,
        &out.join("tokens.rs"),
    )
    .unwrap_or_else(|e| panic!("{e}"));
}
