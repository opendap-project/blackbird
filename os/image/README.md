# Image

The Blackbird OS image definition, built with [mkosi](https://github.com/systemd/mkosi) inside a Debian build VM: by developers with `opendap image build <profile>` (the host CLI), by maintainers with `odw image build <profile>`.

One definition serves every device ([ADR 0014](../docs/adr/0014-devices-from-board-support-packages.md)): profiles are output formats only, and a device is a board support package that the build includes ([contract](../bsp/contract.md)). mkosi reads `mkosi.conf`, then `mkosi.conf.d/` in order, then the profile.

## `mkosi.conf`

What every output shares: the distribution (Debian trixie, from the one mirror the image's APT sources and `odw security-check` follow), the output folder and its package manifest, and the package cache.

## `mkosi.conf.d/`: the content, by concern

| Concern | Outputs | What it configures |
|---|---|---|
| `20-kernel` | all | The kernel's APT source and pinning (trixie-backports, [ADR 0002](../docs/adr/0002-debian-trixie-with-backports-kernel.md)), kept in the image and given to the build sandbox too (`SandboxTrees=`); the kernel modules left out because no OpenDAP device, HAT or peripheral can have their hardware (datacenter fabrics and adapters, cluster file systems, hypervisor guests, PC graphics cards). Every other module stays; a board support package trims further only what its board cannot use. `depmod.postinst.chroot` registers the modules that build scripts installed (a board support package's) before mkosi applies that filter, which resolves modules by name |
| `30-base` | all | The base system: systemd, udev, D-Bus, OpenSSH, `systemd-repart`; host name, locale, time zone |
| `40-slim` | all | Documentation, manual pages and translations of system tools left out (OS-021): dpkg's path filters (`mkosi.sandbox/etc/dpkg/dpkg.cfg.d/01-blackbird-slim`, build time only; copyright files stay), applied again by `slim.postinst`, from mkosi's sandbox where dpkg reads them, to the essential packages that mkosi unpacks before dpkg |
| `50-storage` | bootable | The partitions `systemd-repart` completes at boot: the ESP, and the root grown to fill its storage |
| `55-boot` | bootable | The quiet product boot: no text on the screen, messages on the serial console only, the boot menu hidden; the "debug" UKI profile is the only boot with consoles and full messages (OS-035); `systemd-boot-update.service` masked (the boot loader is updated with the system) |
| `60-session` | bootable | The composer's session: the display stack, the `blackbird` user, `systemd-sysext` for development extensions, the power-key policy, `graphical.target` as the default; and the packaging trees of the composer, the boot UI and the status LED (`composer/packaging`, `apps/boot/packaging`, `apps/statusled/packaging`: their units, presets, PAM service and udev rule) until Blackbird OS packages install them |
| `65-power` | bootable | `/usr/lib/blackbird/power` and its socket (below) |
| `70-network` | bootable | DHCP and mDNS on any wired link that no board support package configures more precisely; `systemd-resolved` |

Bootable concerns match the `disk` profile by name (`[Match] Profiles=disk`), because mkosi reads `mkosi.conf.d/` before the profile.

Units are enabled by systemd presets (`usr/lib/systemd/system-preset/`), which mkosi applies when it builds the image: each package or concern ships the preset for its own units (`60-blackbird-composer`, `60-blackbird-statusled`, `60-blackbird-session` for `systemd-sysext` and the board's device description, `65-blackbird-power`, `70-blackbird-network`), and a board support package ships its own. No build script enables a unit.

## `mkosi.profiles/`: output formats

| Profile | Output | Use |
|---|---|---|
| `disk` | `blackbird-os-disk.raw`, a bootable UEFI disk image (kernel in a unified kernel image, systemd-boot) | Every device, with its board support package. The build includes the virtual board's ([emulator](../../emulator) `export/bsp`) and the development key (root over SSH, never in a device image); `--bsp PATH` includes another board's instead, without the key |
| `oci` | `blackbird-os-oci`, a container image | Tools and tests on developer hosts that do not need the full system |
| `sysroot` | `blackbird-os-sysroot.tar.zst` | Headers and libraries for cross-builds on the host (`opendap sysroot install`), never shipped |

What a build passes to each profile from the rest of the root (the board support package, the development key, the fonts) is data in [`profiles.toml`](profiles.toml), read by both `opendap image build` and `odw image build`; every profile has a row (`os/tests/test_profiles.py`).

The image carries no virtual model and no virtual-board item: those are in the virtual board's support package, which reads the running model's description from the board.

## Power and boot modes

`mkosi.conf.d/65-power/mkosi.extra/usr/lib/blackbird/power` restarts into a boot mode of the device: `normal`, `debug` when the image has the debug entry, and whatever a board support package adds as `/usr/lib/blackbird/boot-modes.d/<mode>` (`--list` names them). The `opendap` CLI and `opendap emulator` call it instead of imitating button combinations. Its errors carry a stable code, a hint and a fix (`mode.unknown`, `input.invalid`, …); the `--serve` answers stay `ok`, the list or `error: …`.

## Identity and scripts

- `mkosi.env` and `mkosi.postinst.chroot`: the system's identity in every output ([ADR 0011](../docs/adr/0011-blackbird-os.md)). `mkosi.env` holds the `OS_*` values (name, ID, version, URLs); the script writes `/usr/lib/os-release` from them (`ID=blackbird`, `ID_LIKE=debian`, no codename), with Debian's file diverted so package upgrades keep it, plus `/etc/issue` and the login message in `/etc/motd` (with Debian's licence and warranty notice). A derivative sets its own values without changing these files ([guide](https://github.com/opendap-project/devkit/blob/main/portal/guides/derivatives.md)).
- `mkosi.conf.d/*/*.chroot`: build scripts; when a step fails, each says on stderr which step and what to run (`tests/cli.sh` checks it).

Build with `opendap image build disk` (or `odw image build disk`); run with the emulator's `opendap emulator start`.
