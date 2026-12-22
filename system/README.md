# System

Blackbird OS system software in Rust: bus, orchestrator, UI runtime, SDK and base services.

## Layout

- `schemas/`, `docs/`, `tests/` (the end-to-end scenarios and the matrix checks)

## Crates

The crates sit at the repository root, in one Cargo workspace; a crate's folder is its name below `blackbird` ([RFC 0022](https://github.com/opendap-project/rfcs/blob/main/text/0022-crate-folders-are-crate-names.md)).

- Domain and primitives (platform-agnostic, tested on the host):
  - `device/` (`blackbird-device`): the device description's domain model (display, controls and their roles)
  - `ui/input` (`blackbird-ui-input`): the input domain (gestures, controls by role, semantic actions, thresholds)
  - `ui/layout` (`blackbird-ui-layout`): layout for large content (virtual lists and grids, anchoring, recycling, prefetch)
  - `ui/media` (`blackbird-ui-media`): media primitives (variants, decode sizes and scheduling, caching tiers, audio buffering, plots)
  - `ui/motion` (`blackbird-ui-motion`): motion primitives (springs, easing, fling decay, interruptible animations, frame budget)
  - `ui/forms` (`blackbird-ui-forms`): fields and forms (text editing, field kinds, binding, validation)
  - `services/audio/analysis` (`blackbird-services-audio-analysis`): audio measurements (meters, FFT spectrum, THD, THD+N, SNR, bit-exact comparison)
  - `ui/splash` (`blackbird-ui-splash`): the splash screen's rasterization, shared by `blackbird-apps-boot` and the composer
  - `platform/` (`blackbird-platform`): the platform contract between programs: every runtime path (the run directory and its markers), named once
  - `bus/model` (`blackbird-bus-model`): the bus's model
- Programs:
  - `composer/` (`blackbird-composer`): the composer, the compositor and interface runtime on Smithay (bring-up; RFC 0012)
  - `apps/player` (`blackbird-apps-player`): the product host in Slint (bring-up: Now Playing)
  - `apps/boot` (`blackbird-apps-boot`): the boot UI (splash screen, the hand-over to the composer)
  - `apps/statusled` (`blackbird-apps-statusled`): the status LED daemon
  - `apps/testbed` (`blackbird-apps-testbed`): the UI primitives activity (SYS-071)
- Build support: `ui/build` (`blackbird-ui-build`), Blackbird UI's published outputs for build scripts, and its tokens (`export/css/tokens.css`) as Rust constants
- The emulator's: `emulator/viewer`, `emulator/audio`, `emulator/qemu/display` (host) and `emulator/bsp/hw` (guest), described in [`emulator/`](../emulator/README.md)
- Test instrumentation: `testing/inject` (`blackbird-testing-inject`, binary `inject`): touch contacts through uinput, in the development extension `odap-dev-testing` only

## Building

Development happens on the host; the virtual T1 only runs what is built ([development workflow](https://github.com/opendap-project/tools/blob/main/env/docs/guides/maintainers/development-workflow.md)).

Run from the repository root:

```sh
cargo test --workspace                 # domain and core crates, natively
cargo bench -p blackbird-ui-layout -p blackbird-ui-input -p blackbird-ui-media -p blackbird-ui-motion   # UI primitive benchmarks (criterion, each crate's benches/)
cargo run -p blackbird-apps-player              # the product UI in a window on the host
odw sysroot install                       # once, and when the image's packages change (tools image/)
odw deploy                                # cross-build the system's programs and run them on the running virtual device
```

Checks: pre-commit runs rustfmt on the Rust files a commit changes; `pre-commit install --hook-type pre-push` adds clippy (`-D warnings`) and the workspace tests before each push. The root's [`check.toml`](../check.toml) lists the stages (fast, full), including clippy for the device target through `odw cross`.

Tests never inherit a hook's `GIT_*` variables: under pre-commit, git exports `GIT_DIR`, `GIT_INDEX_FILE` and others, and a test whose git inherits them acts on the repository being committed. The Rust tests remove them from every child process (`env_remove`), and `tests/e2e/run.py` after its imports. Each language's protection is in the Developer Toolkit's [rule](https://github.com/opendap-project/tools#tests-never-inherit-a-hooks-git-variables); `odapkit audit` flags a test file that runs git without it.

`blackbird-apps-player`, `blackbird-composer` and `blackbird-ui-splash` read Blackbird UI's published outputs (`export/`, `brand/svg/`), found in this checkout's `ui/` through `blackbird-ui-build`; the colours and durations they draw with themselves come from `export/css/tokens.css`, never typed by hand. Each program declares what `odw deploy` installs in its own `Cargo.toml` (`[package.metadata.opendap.deploy]`: the development extension and the units to restart).

## License

This repository follows the [REUSE](https://reuse.software) layout: license texts live in `LICENSES/` and `REUSE.toml` maps each path to its license.

- Default: **GNU GPL v3.0 or later** (`GPL-3.0-or-later`)
- Markdown files: **Creative Commons Attribution-ShareAlike 4.0** (`CC-BY-SA-4.0`)
- `schemas/`: **Mozilla Public License 2.0** (`MPL-2.0`)
- `docs/`: **Creative Commons Attribution-ShareAlike 4.0** (`CC-BY-SA-4.0`)
- SDK crates, the libraries others build on: **Mozilla Public License 2.0** (`MPL-2.0`): `blackbird-device` (device model), `blackbird-platform` (platform contract), `blackbird-ui-input`, `blackbird-ui-layout`, `blackbird-ui-motion`, `blackbird-ui-forms`, `blackbird-ui-media` (UI primitives) and `blackbird-services-audio-analysis` (audio measurements). The programs, `blackbird-ui-splash` and `blackbird-ui-build` stay `GPL-3.0-or-later`. The root's `REUSE.toml` and `ui/REUSE.toml` map the crates' folders.

Copyright © 2026 The OpenDAP Project.
