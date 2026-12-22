// The design tokens, fonts and icons come from Blackbird UI's published outputs (its export/),
// found in this checkout's ui/ (blackbird-ui-build), never from its sources.

fn main() {
    let ui = blackbird_ui_build::published(
        &["export/slint", "export/fonts", "export/icons"],
        "run blackbird-ui's generators (tokens/generate.py, icons/icons.py)",
    )
    .unwrap_or_else(|e| panic!("{e}"));
    let config = slint_build::CompilerConfiguration::new()
        .with_library_paths([("blackbird".to_string(), ui.join("export"))].into());
    slint_build::compile_with_config("ui/product.slint", config).unwrap();
}
