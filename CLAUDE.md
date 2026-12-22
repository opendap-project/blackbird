# blackbird

One folder per former repository (`emulator/`, `os/`, `system/`, `ui/`), and one Cargo workspace at the root whose crates sit at their names' folders (`composer/`, `apps/<app>`, `ui/<module>`, `emulator/…`, `testing/inject`).

<!-- >>> odapkit sync: managed block from the workspace templates; edit them, not this block -->
Part of [OpenDAP](https://github.com/opendap-project). This repository is Open Source.

Contributor rules (English, confirmed information only, REUSE licensing, the `docs/` layout and its skills): the [contributor guide](https://github.com/opendap-project/.github/blob/main/CONTRIBUTING.md).
<!-- <<< odapkit sync -->

## Working here

- Each folder has its own `CLAUDE.md` with its rules; read the one for the folder you change.
- A crate's folder is its name below `blackbird` ([RFC 0022](https://github.com/opendap-project/rfcs/blob/main/text/0022-crate-folders-are-crate-names.md)): a new crate `blackbird-x-y` goes in `x/y/`, never under a `crates/` folder. Run `cargo` from the root (`CARGO_BUILD_JOBS=4` on the shared machine).
- Requirements are edited in each folder's `docs/requirements/requirements.toml`; its README is rendered with `odapkit req render` and never edited by hand.
