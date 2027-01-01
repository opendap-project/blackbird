# Virtual devices

Virtual OpenDAP devices that run on a developer host with QEMU, as close to the hardware as QEMU allows. Early open development: one model today, the virtual T1.

A virtual device is a **model** over **hardware layers**: a SoC, a board, a faceplate and HATs. Each layer brings the QEMU devices that stand in for its hardware and its part of the device description. The board hands that description to the guest, so one Blackbird OS image runs every model. [Specification](docs/specs/virtual-devices.md).

```sh
opendap emulator models                  # the models
opendap emulator start --window --wait   # run the virtual T1 in a window, kept on top (--no-on-top; --model picks another)
opendap emulator input tap 160 428       # touch; also input press ROLE [ROLE…] (combinations), screen capture, usb, sd
opendap emulator power battery 30        # the simulated battery and charger
opendap emulator reboot --mode debug     # a boot mode, once (reboot --list: the device's modes)
opendap emulator status --json           # state and endpoints, for other tools
opendap emulator stop
```

`opendap emulator` is the `opendap` CLI's developer plugin, `runner/bin/opendap-emulator`. The CLI finds a plugin beside itself or on `PATH`, so put `<blackbird>/emulator/runner/bin` on `PATH` (`export PATH="$PWD/emulator/runner/bin:$PATH"` from the root); until then `opendap emulator` answers `command.unknown`. Without the CLI, run `runner/bin/opendap-emulator` the same way. The root's `tools.toml` describes the plugin for discovery; it does not install it. Its variables are `OPENDAP_IMAGE`, `OPENDAP_DEV_KEY` and `OPENDAP_EMULATOR_*` ([specification](docs/specs/virtual-devices.md)).

It needs QEMU and a Blackbird OS `disk` image built with the virtual board's support package: `opendap image build disk` in `os/image` (the host CLI; maintainers also have `odw image build disk`). For a LAN address, install socket_vmnet once with `odw vmnet install`.

## Layout

- `layers/` — hardware layers by kind (`soc/`, `boards/`, `faceplates/`)
- `models/` — device models
- `runner/bin/opendap-emulator`, `runner/src/blackbird_emulator/` — the tool and its modules
- `export/bsp/` — the virtual board's support package, included in Blackbird OS `disk` images by `opendap image build disk` (and `odw image build disk`), as `os/image/profiles.toml` lists
- `viewer/`, `audio/`, `qemu/display/` — the simulator window, its audio and QEMU's D-Bus display client (host crates); `bsp/hw/` — the board's own program in the guest. They build in the root's Cargo workspace (`blackbird-emulator-*`, RFC 0022)
- `docs/` — requirements and specification

## License

This folder follows the [REUSE](https://reuse.software) layout: license texts live in the root's `LICENSES/` and the root's `REUSE.toml` maps each path to its license.

- Default: **GNU GPL v3.0 or later** (`GPL-3.0-or-later`)
- `layers/` and `models/`: **Mozilla Public License 2.0** (`MPL-2.0`), so others can compose their own devices from them
- Markdown files and `docs/`: **Creative Commons Attribution-ShareAlike 4.0** (`CC-BY-SA-4.0`)

Copyright © 2026 The OpenDAP Project.
