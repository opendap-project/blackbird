# ADR 0014: Devices come from board support packages; profiles are output formats

- **Status:** Accepted
- **Date:** 2026-12-31
- **Basis:** OS-004, OS-010
- **Amends:** [ADR 0004](0004-image-lifecycle.md), "one image definition (mkosi) with three outputs: `t1` (the device), `qemu` and `oci`"

## Context

ADR 0004 gave the image definition three outputs, one of them a device (`t1`) and one a virtual machine (`qemu`). A device's specifics are tuning, and tuning lives in board support packages, not in the OS (OS-004). The virtual board already ships its specifics as a board support package (`emulator/export/bsp`), included at build time, while the `qemu` profile still carries the session stack, quiet boot and network next to items only the virtual board needs. A `t1` output would have repeated that mix for a second device.

## Decision

- **Profiles are output formats only:** `disk` (a bootable disk image, formerly `qemu`), `oci` (a container image) and `sysroot` (the cross-build sysroot). No profile names a device.
- **A device is a board support package** included at build time: the virtual T1's from `emulator/`, the T1's from the t1 board. A board support package adds and trims through a fixed set of mkosi settings and provides the units the OS orders against by generic names, such as `blackbird-device-description.service`; the OS never names a board's units.
- What every bootable image needs (the session stack, quiet boot, the network) is configured by concern in the image definition, whatever the output format.
- The rest of ADR 0004 stands: A/B partitions, the verified read-only root, the signed FIT images, packaging, flashing and updates.

## Consequences

- One image definition serves every device; adding a device is adding a board support package, never a profile.
- The OS publishes the board support package contract and checks every board support package against it.
- The `qemu` profile's virtual-board-only items move to the emulator's board support package.
