// The system layers' design tokens and fonts come from Blackbird UI's published outputs (its
// export/), found in this checkout's ui/ (blackbird-ui-build), never its sources.
// Glyphs are embedded for the software renderer: the composer needs no font files at run time.
// The tokens the compositor draws with itself are the model's (blackbird-composer-model).

fn main() {
    let ui = blackbird_ui_build::published(
        &["export"],
        "run the generators in ui/ (tokens/generate.py, icons/icons.py)",
    )
    .unwrap_or_else(|e| panic!("{e}"));
    let config = slint_build::CompilerConfiguration::new()
        .with_library_paths([("blackbird".to_string(), ui.join("export"))].into())
        .embed_resources(slint_build::EmbedResourcesKind::EmbedForSoftwareRenderer);
    slint_build::compile_with_config("ui/layers.slint", config).unwrap();
}
