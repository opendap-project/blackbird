# Boot UI packaging

The files the boot UI's package installs besides its program, as a tree (`tree/`). Until Blackbird OS packages exist (os ADR 0004), the image definition installs this tree into every bootable image (`os/image/mkosi.conf.d/60-session`), and the program arrives as a development system extension (`opendap deploy`).

| Path | Purpose |
|---|---|
| `usr/lib/systemd/system/blackbird-boot.service` | The splash screen from the moment a display device appears until the composer takes the display (not in the debug boot mode) |
| `usr/lib/systemd/system/blackbird-boot-cover.service` | Covers a restart of the composer; started by the composer's unit when it stops |
| `usr/lib/udev/rules.d/70-blackbird-boot.rules` | Starts `blackbird-boot.service` when a display device appears |

Neither unit is enabled: udev and the composer's unit start them, so the package ships no preset.
