# Board support package contract

- **Status:** Draft, 2026-12-31.
- **Schema:** `blackbird.bsp/v1` ([`schemas/bsp.schema.json`](../../schemas/bsp.schema.json)).
- **Builds on:** OS-004 (tuning lives in board support packages, not in the OS), [ADR 0014](../docs/adr/0014-devices-from-board-support-packages.md) (a device is a board support package; profiles are output formats), the [hardware support spec](../../device/docs/specs/hardware-support.md) §3 (the device description) and §5 (one board support package per board).

What a board support package (BSP) gives a Blackbird OS image, and what the image may expect from it. The image definition names no board; a build includes one BSP (`opendap image build --bsp PATH` or `odw image build --bsp PATH`, `mkosi --include=<bsp>`). `os/bsp/check.py` checks a BSP against this contract; pre-commit runs it on every BSP in this repository.

## 1. Layout

A BSP is a directory with:

| Path | Contents |
|---|---|
| `bsp.toml` | The manifest (§2) |
| `mkosi.conf` | The settings it makes (§3); paths are relative to the BSP |
| `scripts/` | Its build scripts, if it builds board modules (§3) |
| `tree/` | The files it installs, through `ExtraTrees=tree` |
| `README.md` | What each setting and file is for |

## 2. Manifest

`bsp.toml`, schema `blackbird.bsp/v1`:

- `[bsp]`: `id` (reverse DNS, `cc.opendap.…`) and `name`.
- `[provides] units`: the contract units it ships in `tree/usr/lib/systemd/system/` (§4). `blackbird-device-description.service` is required.
- `[provides] boot_modes`: the boot modes it adds (§5), possibly none.

## 3. mkosi settings

A BSP adds and trims; it never changes what the OS is. It may set only these settings, all in `[Content]` except `WithNetwork=`:

| Setting | For |
|---|---|
| `ExtraTrees=` | Its own `tree/` (a folder of the BSP, never outside it) |
| `Packages=`, `RemovePackages=` | The board's drivers and firmware packages, and what the board does not need |
| `RemoveFiles=` | Files the board does not need (a devicetree a board without one) |
| `KernelCommandLine=` | The board's kernel arguments |
| `KernelModulesInclude=`, `KernelModulesExclude=` | Kernel modules kept or dropped for the board |
| `KernelModulesInitrdInclude=`, `KernelModulesInitrdExclude=` | The drivers the board's initrd needs |
| `BuildScripts=`, `BuildPackages=` | Board modules or programs that no package provides, built against the image's own kernel headers by the BSP's own scripts (files of the BSP), installed through `$DESTDIR`; the image definition registers their modules (`depmod`) before mkosi filters the modules |
| `[Build] WithNetwork=` | Only for build scripts that download a pinned source and check its hash |

Output, distribution and identity settings, and every other build setting, belong to the image definition and to derivatives (os ADR 0012), never to a BSP.

## 4. Units

- **`blackbird-device-description.service`** (required): puts the board's device description (`opendap.device-description/v1`) at `/run/blackbird/device/description.toml` before `sysinit.target` and the composer, from wherever the board keeps it (the virtual board: QEMU's fw_cfg; a real board: its identification). The image orders against this name and enables it; nothing in the image names any other unit of a BSP.
- A BSP's own units (a board's hardware daemons) carry the board's name and are enabled by the BSP's own preset (`tree/usr/lib/systemd/system-preset/`, which mkosi applies when it builds the image), never by the image definition. The image's preset enables `blackbird-device-description.service`.

## 5. Boot modes

`/usr/lib/blackbird/power` restarts the device into a boot mode: `normal`, `debug` when the image has the debug entry, and each mode a BSP adds as an executable `tree/usr/lib/blackbird/boot-modes.d/<mode>`, listed in `[provides] boot_modes`. A BSP never redefines `normal` or `debug`.

## 6. What a BSP never touches

The OS's identity (`usr/lib/os-release`, `etc/os-release`), its package sources (`etc/apt/`) and its power program (`usr/lib/blackbird/power`) are written by the image definition only.
