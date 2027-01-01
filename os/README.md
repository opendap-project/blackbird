# Blackbird OS

Blackbird OS, the operating system of OpenDAP devices: the image definition, its profiles and releases. The T1 is its first device; a device's specifics come from its board support package, never from this definition.

To build your own custom ROM based on Blackbird OS, see the [guide](https://github.com/opendap-project/devkit/blob/main/portal/guides/derivatives.md) and the [derivative template](https://github.com/opendap-project/devkit/tree/main/templates/derivative) of the OpenDAP Developer Kit.

## Layout

- `image/` — the image definition (built with `opendap image build`, or the maintainers' `odw image`; outputs in `image/mkosi.output/`)
- `bsp/` — the [board support package contract](bsp/contract.md) (schema `blackbird.bsp/v1`) and `check.py`, its conformance check, run by pre-commit on every board support package in this repository
- `docs/`
- `tests/cli.sh` — the command-line contract of the image's own commands and build scripts, checked on the host without a device or the build VM; run by pre-commit

## License

This folder follows the [REUSE](https://reuse.software) layout: license texts live in the root's `LICENSES/` and the root's `REUSE.toml` maps each path to its license.

- Default: **GNU GPL v3.0 or later** (`GPL-3.0-or-later`)
- Markdown files: **Creative Commons Attribution-ShareAlike 4.0** (`CC-BY-SA-4.0`)
- `docs/`: **Creative Commons Attribution-ShareAlike 4.0** (`CC-BY-SA-4.0`)

Copyright © 2026 The OpenDAP Project.
