//! Build support for the crates that draw with Blackbird UI's published outputs (`ui/export`,
//! `ui/design/brand`): the folder that holds them, found from this crate's own place in the checkout
//! (`ui/build` sits in `ui/`, RFC 0022), and its CSS tokens as Rust constants (`tokens`).
//! The crates that use it are in the same repository, so no other checkout is looked up.

use std::path::{Path, PathBuf};

pub mod tokens;

/// Blackbird UI's folder: this crate's parent.
pub fn ui_dir() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .expect("ui/build has a parent folder")
        .to_path_buf()
}

/// Blackbird UI's folder, once every path in `paths` exists under it; each is a rerun trigger of
/// the calling build script. `hint` says how to produce a missing one.
pub fn published(paths: &[&str], hint: &str) -> Result<PathBuf, String> {
    published_in(&ui_dir(), paths, hint)
}

fn published_in(root: &Path, paths: &[&str], hint: &str) -> Result<PathBuf, String> {
    for rel in paths {
        let p = root.join(rel);
        if !p.exists() {
            return Err(format!("{} not found: {hint}", p.display()));
        }
        println!("cargo:rerun-if-changed={}", p.display());
    }
    Ok(root.to_path_buf())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_ui_folder_holds_the_published_outputs() {
        let ui = ui_dir();
        assert_eq!(ui.file_name().and_then(|n| n.to_str()), Some("ui"));
        assert!(ui.join("export/css/tokens.css").is_file());
    }

    #[test]
    fn a_missing_output_names_the_path_and_the_hint() {
        let root = std::env::temp_dir().join(format!("bb-ui-build-{}", std::process::id()));
        std::fs::create_dir_all(root.join("export")).unwrap();
        assert_eq!(published_in(&root, &["export"], "run it").unwrap(), root);
        let e = published_in(&root, &["export/css/tokens.css"], "run the generator").unwrap_err();
        assert!(e.contains("tokens.css not found: run the generator"), "{e}");
        let _ = std::fs::remove_dir_all(&root);
    }
}
