# Virtual devices

- **Status:** Draft, 2026-10-23.
- **Requirements:** VD-001 to VD-007; OS-016, OS-019 and OS-035; cli TK-018.
- **Builds on:** the [hardware support spec](../../../device/docs/specs/hardware-support.md) (layers H0–H5, device descriptions, adapters); the [development workflow](https://github.com/opendap-project/tools/blob/main/env/docs/guides/maintainers/development-workflow.md).

## 1. Summary

1. **A virtual device is a model over hardware layers.** Each layer describes one part of the hardware: SoC, board, faceplate, HATs. A model names one layer of each kind, and the device is what they make together (VD-005).
2. **Each layer brings two things:**
   - the QEMU devices that stand in for its hardware;
   - its part of the device description, for example the faceplate's display and controls.
3. **The board hands the description to the guest.** It goes through QEMU's fw_cfg, as a real board is identified by its hardware. The Blackbird OS image carries no model, so one image runs every model.
4. **What QEMU cannot provide is shown by the toolkit** (TK-018).

## 2. Layout

| Path | Contents |
|---|---|
| `layers/soc/` | H0: `qemu-virt-aarch64`, with cores and memory (runner) |
| `layers/boards/` | H1: `virtual-t1-board`: named connectors, the presses and the status LED (description); storage, management link, USB-C host, microSD, PMIC, audio output and probes (runner) |
| `layers/cases/` | The case: `t1-concept-case`, its body and side keys (window) |
| `layers/faceplates/` | H3: `virtual-touch`: the panel, touch, the controls with their roles, the status LED and the light sensor (description); each control's QEMU key, the host's keys and pointer, probes (runner); its front (window) |
| `layers/hats/` | H4: none yet |
| `models/` | `virtual-t1`: its identity, and one layer per kind |
| `runner/bin/opendap-emulator` | The tool: every command, generated from its parser, in §8; each takes `--json` and prints its result as a JSON document (its own schema where it has one: `blackbird.emulator-status/v1`, `blackbird.emulator-hardware/v1`, `blackbird.emulator-frame/v2`; otherwise `blackbird.emulator-result/v1`, in `schemas/`) |
| `runner/src/blackbird_emulator/` | Its modules: `compose` (model and layers to description and QEMU arguments), `tomlw` (its one TOML writer), `instance` (one running device), `qemu` (the program, firmware, sound, LAN and machine arguments), `macos` (the window's app bundle), `qmp`, `paths` (blackbird's own folders, from the checkout that holds the emulator; the state and key folders), and `cli`, one module per command domain (`model`, `lifecycle`, `ui`, `input`, `media`, `power`) |
| `bsp/hw/` | `blackbird-emulator-bsp-hw`, the board's own program in the guest (`/usr/lib/blackbird/emulator-hw`): the status LED and the ambient light sensor as uhid devices, and the microphone's privacy light. Its modules: `uhid` (the kernel's events as bytes), `led` and `als` (each device's answers, no I/O), `ipc` (the state files and FIFOs under `/run/blackbird/emulator`), `board` (the loop) |
| `export/bsp/` | The virtual board's support package for Blackbird OS images (a mkosi config directory): the description from fw_cfg, the network links, the USB device port, the initrd's drivers |

**Rules:**

- A layer is up to three files in its kind's folder, each with its schema in blackbird's `schemas/`: `<id>.toml`, what the layer is and what it gives the device description (`blackbird.emulator-layer/v1`); `<id>.runner.toml`, what only the runner uses (`blackbird.emulator-layer-runner/v1`): QEMU arguments and the values their templates read, probes, the window's keyboard, and each control's QEMU key, joined to the description's control of the same role; `<id>.window.toml`, what the simulator window draws (`blackbird.emulator-layer-window/v1`): the case, the faceplate's front. A model is `blackbird.emulator-model/v1`. A table in the wrong file, or in two files, is an error.
- A control's place (`offset_mm` from the top of the display's visible area, `length_mm` as it shows) is derived from the case's key of the same role: the display's top (its front position plus half its height) minus the key's `y_mm`, and the key's length plus its bevel on each side. A layer states a place only where no case gives one.
- A layer never names a model.
- A model names layers by id, never QEMU devices.
- Run-time values come from the tool: `run.disk`, `run.ssh_port`, `host.audio`, `run.sound` (the sound card's backend: QEMU's D-Bus audio with the simulator window, ADR 0003; the host's audio otherwise). With the QEMU that `odw qemu install` builds ( OpenDAP's audio patches; its version line names the patch set) both directions skip QEMU's mixing engine; the state's `sound-input` file records which, and the window is told with `--input-direct`.
- Controls are pressed by role; a control's QEMU key (`qcode`) is in the runner file and the description leaves it out.
- A board layer may carry the device's `presses` and `status_led` (hardware support spec §3, RFC 0024); the description writes them after every layer's other sections. The virtual T1's board carries the T1's values, checked against the T1 controls and status LED record in t1's product export at the tag `component.toml` pins (`blackbird_emulator.t1_record`, through `odw component export t1 product`).
- The tool is the `opendap` CLI's developer plugin `opendap emulator`, the executable `runner/bin/opendap-emulator`, described in the root's `tools.toml`. The CLI runs a plugin found beside itself or on `PATH` (host `opendap-cli.md` §1), so a checkout puts `<blackbird>/emulator/runner/bin` on `PATH`; without the CLI, the executable takes the same arguments ([RFC 0017](https://github.com/opendap-project/rfcs/blob/main/text/0017-naming-and-topology.md) §5; it was `odap-vdev`). It reads no maintainer variable, only `OPENDAP_*`: `OPENDAP_IMAGE`, `OPENDAP_DEV_KEY`, and its own `OPENDAP_EMULATOR_MODEL`, `OPENDAP_EMULATOR_SSH_PORT`, `OPENDAP_EMULATOR_VNC_DISPLAY`, `OPENDAP_EMULATOR_NET`, `OPENDAP_EMULATOR_LAN_SOCKET`, `OPENDAP_EMULATOR_WINDOW` and `OPENDAP_EMULATOR_WINDOW_ZOOM`; the window reads `OPENDAP_EMULATOR_FRAMES_LOG`, `OPENDAP_EMULATOR_SNAPSHOT` and `OPENDAP_EMULATOR_TRACE`.
- Run state lives in `~/.local/state/opendap/emulator/<model>/`, never in a repository. The image is `OPENDAP_IMAGE`, else the build output in blackbird's `os/image/mkosi.output/` (the checkout that holds the emulator), else the user's released images; the development key is the one `opendap dev-key` keeps (`~/.local/share/opendap/dev-ssh`).
- A new model is a new file in `models/`, or new layers combined differently, such as the no-display and round-display fixtures of the hardware support spec §8.

## 3. Boot

- **Product boot.**
  - The firmware does not wait and draws nothing.
  - systemd-boot's menu is hidden.
  - The kernel and systemd are quiet, and print only to the serial port.
  - No console runs, on the screen or on the serial port.
  - The screen goes straight to the interface (OS-035).
- **Debug boot mode.**
  - It is the image's "debug" boot entry: a UKI profile with `blackbird.debug`, full messages, and a login on the screen and on the serial port.
  - Reach it with `opendap emulator reboot --mode debug` (or `opendap device reboot --mode debug`), which asks the device's `/usr/lib/blackbird/power` to boot it once.
- **Boot image.** On the T1 the boot image is U-Boot's logo, and the composer's first frame draws the same image before the interface (system composer spec §9). Not built yet: on the virtual board the screen is dark until the interface.

## 4. Window

`opendap emulator start --window` opens the display at the panel's pixels, 1:1. The GPU starts at the panel's size and the firmware never resizes it, so the window opens at the right size and keeps it (VD-007). `OPENDAP_EMULATOR_WINDOW_ZOOM=fit` scales the picture with the window instead.

On macOS the window belongs to an app bundle named after the model ("Virtual T1"), with the OpenDAP app icon, which gives it a name in the Dock and lets automation address it.

The window is the simulator window ([ADR 0001](../adr/0001-simulator-window.md)): the display, framed by the front of the device, and a sidebar that folds away. The display reaches it from QEMU's D-Bus display ([ADR 0002](../adr/0002-display-over-dbus.md)), each change as the guest draws it, and the pointer goes back the same way. The window shows motion, but it is not where motion is judged: QEMU and the host's compositor each add their own timing; `odw motion --qmp` measures the device's display, and `OPENDAP_EMULATOR_FRAMES_LOG=FILE` logs what the window receives.

The front is composed from two layers, as the device is.

- **The case layer** (`layers/cases/`, a model's `case`; its window file) is the body with its side keys. For the T1 it is the concept's 3D model:
  - a 59.5 × 94.3 mm squircle (exponent 3.6) with a 0.6 mm bevel and a 1 mm lip around the inset faceplate;
  - graphite polymer with a grip texture;
  - Action an anodised orange disc, the volume halves and Main's crested pill in satin silver, each drawn as its silhouette from the front.
- **The faceplate layer's `[front]`** (its window file) is its surface in the case's opening (glass on the touch faceplate) and its parts by kind: the display (its size and shape from the faceplate's `[display]`), sensors, the status LED, microphones, and on other faceplates their own buttons and dials, which the window presses by role.

The window draws the front once, at the display's density and twice that for a sharp picture, and lays the live display, the keys and the LED over it. Sizes beyond the requirements are the concept model's, set by eye (UNVERIFIED), until the case and the faceplate export their geometry.

The sidebar has three pages, Controls, Instruments and Tasks; the page shown, its switches and the input's source hold across restarts (`view.json`, beside the device's state). Controls fits without scrolling, with the design system's icons. It holds:

- the controls, held while the mouse button is down, and Screenshot, which is the combination Main + Volume − (held 2 s, the power menu), so the gesture itself is tested;
- the battery level and the charger, as a slider and a switch;
- microSD (the hardware's own card: the board layer's `[microsd] card_size`, up to 2 TB, 1 GiB when unset, a sparse image in the instance's state), USB disk and USB DAC, as switches;
- Save PNG (the display as the host sees it, to the Desktop, without the OS), reboot, debug boot and power off.

Instruments measures the device while the page shows (nothing runs while it is hidden):

- the output and the input (ADR 0003): per channel meters, a spectrum or a spectrogram of the last 42 s, and a sine's THD, THD+N and SNR, on the exact streams; whether this computer plays the output; what the device records (any of this computer's inputs, a 997 Hz test tone at -6 dBFS, or silence);
- the energy of the board's battery model: level, power, voltage, current, temperature, time and charger, with two-minute graphs, and what the model does not simulate;
- the probes: every signal the device's layers declare for observation (`[[probes]]`, runner only, VD-010), with what it reads now. A probe's `name` is the point it stands for on the hardware, its `kind` what it carries (`pcm`, `rgb`, `lux`, `power`), its `source` where the simulator reads it (`audio:out`, `audio:in`, `board:led`, `board:als`, `power_supply:battery`); the virtual T1's are `soc-dac`, `battery`, `mic-adc`, `status-led` and `ambient-light`;
- the device's CPU, memory and load.

Tasks is a task manager for the device: every process (kernel threads on demand) with its state, CPU and memory, sorted by any of them and held in place under the pointer; two-minute graphs of the device and of the chosen process; and end, kill, pause, resume and priority, refused on init and on kernel threads.

Every control shows the hardware's state, never the system's: a card is in from the moment it is in its socket, mounted or not. A change in flight locks its control until the hardware has it (the switch reads "Inserting…", "Unplugging…"); a reboot locks the power actions until the device has gone down and answers again. The battery and the charger are the board's battery model on the device, so they take changes once it runs and say so until then. Every setting the window or `opendap emulator` makes holds across reboots, as a real device keeps its charge and its light: the debug UI mode, the battery, the charger and the light are recorded on the device (`/var/lib/blackbird/emulator/settings`, the board's `emulator-settings`) and put back at boot before the composer starts, so the first frame already follows them; the attachments are the virtual machine's own and never change with a reboot. The line under the name is the device's state; notes (a saved file, an error) show at the bottom for a few seconds.

The keyboard drives the whole window, with the mouse or without it, and with the sidebar folded:

| Keys | Does |
|---|---|
| Space or Enter, P, ↑, ↓ | Action, Main, Volume + (the upper button), Volume − (the lower one), held as long as the key |
| ← → | A keyboard's arrows, not buttons (the buttons stand vertically): a focused slider takes them, → more, ← less |
| S | Screenshot (Main + Volume −), held |
| ⌘S, ⌘R, ⌘⇧R, ⌘⇧P | Save PNG, reboot, reboot into debug, power off |
| ⌘1 … ⌘4 | microSD, USB disk, USB DAC, charger, in or out |
| ⌘− / ⌘= | Battery −5 % / +5 % |
| ⌘\, ⌘K | Fold the sidebar; the bindings (closed by its X, a click outside or Esc) |

The window has a QMP monitor of its own, so the tools keep theirs while it is open. The display takes the pointer as a finger, the drawn buttons press, and the host keys the faceplate layer names in its runner-only `[[host_keys]]` table (Space, ↑, ↓, P) press their roles: the window turns each one into its control's own key, so the device description lists only the device's four keys. `--no-frame` shows the display alone. `opendap emulator window` opens it for a running device, and `OPENDAP_EMULATOR_SNAPSHOT=FILE.png` saves the window as drawn, for checks without a person. QEMU's own window remains with `OPENDAP_EMULATOR_WINDOW=qemu`.

The window stays above other windows by default, so it stays in view while you work in an editor or a terminal; `--no-on-top` turns that off. The simulator window sets its level when it is created. For QEMU's own window, whose cocoa display has no such option (QEMU 11.1), opendap emulator builds a small library with the system's clang (`host/macos/window-on-top.m`, kept in `~/.cache/opendap/emulator/`) and loads it into QEMU only. The host's pointer acts as a finger and its keys as the controls.

## 5. Fidelity

Each part of the T1 reference board (board BOM v1.7) and what the `virtual-t1` model offers in its place.

| T1 | Virtual T1 | Level |
|---|---|---|
| RK3566, 4 × Cortex-A55 | 4 cores of the host CPU (HVF on macOS, KVM on Linux); aarch64 | Same ISA and core count. Timing, power and thermal behaviour are not those of the A55, so measure them on the T1 |
| LPDDR4X 4 GB | 4 GB | Same |
| eMMC 32 GB | virtio-blk, 32 GB | Same size; a different bus |
| microSD socket | `sdhci-pci` with an `sd-card`, empty at boot; `opendap emulator sd insert FILE` and `sd eject` | Same class (SD host, `mmcblk`), with insertion and removal |
| 320 × 480 panel (ILI9488 on DSI) | virtio-gpu over MMIO, starting at and preferring 320 × 480 | Same pixels; DRM/KMS without hardware planes, and no 3D (Mesa renders in software). The firmware does not drive it, so boot shows no text and the window keeps its size |
| Touch (faceplate HID) | virtio-multitouch; `blackbird-testing-inject` (`testing/inject`, uinput) for full contacts in tests | Same class. QEMU 11.1.2 passes no contacts from QMP to the multi-touch device |
| — (simulator window) | virtio-tablet, used as one finger by `blackbird-composer`; `opendap emulator input tap / swipe` | Host mouse over the window acts as a finger (QEMU's D-Bus display, ADR 0002) |
| Buttons: action, volume + and −, main | virtio-keyboard: `KEY_PLAYPAUSE`, `KEY_VOLUMEUP`, `KEY_VOLUMEDOWN`, `KEY_POWER`, plus the host keys Space, ↑, ↓ and P with the same roles (the faceplate layer) | Same roles; `opendap emulator input press ROLE [ROLE…]` (several roles: a combination, pressed and released together), or the keyboard in the window. Holding `main` 8 s cuts the power, as the board's PMIC (`[pmic]` in the board layer) |
| CS43198 DACs, 3.5 mm and 4.4 mm outputs | virtio-sound through QEMU's D-Bus audio to the simulator window, which plays it on the host and measures it on the exact stream (ADR 0003) | One generic output; no DAC filters, gain stages, DSD or jack detection; what is measured is the stream the SoC sends the DAC |
| USB-C in host mode (USB DAC, drives) | `qemu-xhci`; `opendap emulator usb plug storage [FILE]` (without FILE, the simulator's own 1 GiB stick, sparse, in the instance's state), `usb plug audio`, `usb unplug` | Same classes (`usb-storage`, UAC through `snd-usb-audio`), plugged at run time |
| USB-C in device mode (ADR 0013: NCM, ACM, mass storage, UAC2) | `dummy_hcd` and the configfs gadget, with this instance as the computer; `emulator-usb-device plug / unplug` | NCM, ACM and mass storage enumerate (checked 2026-10-23). UAC2 cannot bind, because `dummy_hcd` has no isochronous transfers, so it is tested on the T1. The host computer itself does not see the gadget |
| Wi-Fi | A second NIC on the host's network through socket_vmnet: bridged to the host's interface (the LAN), or vmnet's shared network | IP on the local network and the internet, mDNS; no radio, scanning or roaming |
| — (cable to a computer) | QEMU's user-mode network, SSH on `127.0.0.1:2222` | The management link the CLI uses (`--target vm`) |
| Bluetooth | None (`hci_vhci` is not built in the image's kernel) | Not emulated |
| Battery and charger (BQ28Z610, BQ25798) | `test_power` (`test_battery`, `test_ac`, `test_usb`); `opendap emulator power battery LEVEL` and `power charger on / off` | Same power-supply class, with level and charging state |
| Status LED (LP5521, RGB) | The virtual board's LED adapter | Shown by the CLI's debug mode (TK-018) |
| Haptics (DRV2605L) | The virtual board's haptics adapter | Shown by the CLI's debug mode (TK-018) |
| NFC tag, TPM 2.0, RP2354A coprocessor, HAT connector | None yet | To add as virtual adapters, shown by the toolkit |

### Values the runner and the board share

- **Ranges.** The battery (0 to 100 %) and the light (0 to 100 000 lx) are the hardware schema's (`schemas/emulator-hardware.schema.json`, `opendap emulator hw --json`). `opendap emulator` reads them from it; the board's `emulator-settings` and the adapter's `MAX_LUX` state the same bounds for the guest, and `tests/test_board.py` compares them.
- **Places.** The battery model's parameters (`/sys/module/test_power/parameters`), the adapter's run directory (`/run/blackbird/emulator`) and the settings tool are named once on the runner's side (`runner/src/blackbird_emulator/board.py`) and checked against the support package's own.
- **Gestures.** A tap's hold (80 ms), a swipe's duration (250 ms) and its steps (20) are `testing/inject/gestures.toml`, read by `inject` on the device (compiled in) and by `opendap emulator input` on the host.

## 6. Networking

- **Management link.** QEMU's user-mode network gives SSH on `127.0.0.1:2222`. It is the link `opendap` uses for `--target vm:<name>` today, and it needs no setup.
- **LAN.** When socket_vmnet runs on the host, the runner adds a second NIC on the host's network.
  - On the bridged socket (`/var/run/socket_vmnet.bridged.en0`), the instance takes an address from the LAN's DHCP, like a T1 on Wi-Fi, so other devices see it.
  - On a shared socket (`/var/run/socket_vmnet`, socket_vmnet in its shared mode, if one runs), the instance is behind vmnet's NAT, and only the host sees it.
  - Either way it has the internet and mDNS, so the host's CLI and Desktop can reach it by name. DNS-SD of the OpenDAP Protocol (`_odap._tcp`) comes with the protocol services.
  - Setup is `odw vmnet install` (one-time; run as yourself, it asks for administrator rights only for the daemon). `OPENDAP_EMULATOR_NET=user` turns the LAN off.
- **Addresses.** The board layer's runner file states both MAC addresses once (`[network]`: `management_mac`, `lan_mac`); the QEMU arguments use them, and the board support package's network files match on the same addresses (`tests/test_board.py` keeps them in step). A board without `lan_mac` gets no LAN NIC.

## 7. What the toolkit shows

The parts a VM cannot emulate still have their adapters on the virtual board, implementing the same `cc.opendap.Blackbird.Hw.*` interfaces (hardware support spec §4). They publish what software asks of them:

- the LED's colour and pattern;
- haptic effects;
- later, the NFC tag's contents and the coprocessor's state.

The CLI's debug mode shows that state as it changes (TK-018), so the LED and haptic design can be developed and tested without a T1. Not built yet: these adapters come with the services that use them.

## 8. Command reference

<!-- >>> opendap emulator reference: generated by blackbird_emulator.cli.reference; do not edit -->

| Command | What it does |
|---|---|
| `opendap emulator models` | the models this checkout defines |
| `opendap emulator describe` | the model's device description (TOML) |
| `opendap emulator frame` | how a window draws the device around its screen (JSON) |
| `opendap emulator qemu-args [KEY=VALUE…]` | the model's QEMU arguments, one per line (for inspection) |
| `opendap emulator start [--window] [--on-top] [--frame] [--wait]` | boot the model in the background |
| `opendap emulator window [--on-top] [--frame]` | open the simulator window of the running device |
| `opendap emulator stop` | orderly power-off |
| `opendap emulator reboot [--mode MODE] [--debug] [--list]` | reboot, optionally into another boot mode |
| `opendap emulator status` | state and endpoints |
| `opendap emulator ssh [-- COMMAND…]` | a shell, or a command, on the device (--json: run it and print its output) |
| `opendap emulator console` | follow the serial console |
| `opendap emulator ui debug [{on,off}]` | the debug UI mode (blueprint), or turn it on or off, in place: nothing restarts |
| `opendap emulator ui activity [name]` | the activity the composer starts in place of the product, kept across reboots, or 'off' (the composer restarts) |
| `opendap emulator input press role… [--hold MS]` | press a control by its role, or several at once (a combination) |
| `opendap emulator input key role {down,up}` | press or release a control by its role, as a finger does |
| `opendap emulator input keyboard key {down,up}` | a key of a keyboard attached to the device, by its Linux name (left, enter…): not a control |
| `opendap emulator input tap x y [--hold MS]` | touch a display pixel |
| `opendap emulator input swipe x1 y1 x2 y2 [--duration MS]` | drag from one pixel to another |
| `opendap emulator screen capture file` | save the display as PNG |
| `opendap emulator usb list` | the USB devices plugged in |
| `opendap emulator usb plug {storage,audio} [file] [--id ID]` | plug a device |
| `opendap emulator usb unplug id` | unplug a device by its id |
| `opendap emulator sd insert [file]` | insert a card: FILE, or the hardware's default card ([microsd] card_size, 1 GiB) |
| `opendap emulator sd eject` | eject the card |
| `opendap emulator hw` | the virtual hardware's physical state: card, USB, charger, battery |
| `opendap emulator power battery [level]` | the level in percent, or set it |
| `opendap emulator power charger [{on,off}]` | whether a charger is connected, or connect or disconnect it |
| `opendap emulator light [lux]` | the light on the ambient light sensor in lux, or set it |
| `opendap emulator led` | the colour the status LED shows (r g b, 0-255) |

<!-- <<< opendap emulator reference -->
