# Status LED packaging

The files the status LED's package installs besides its program, as a tree (`tree/`). Until Blackbird OS packages exist (os ADR 0004), the image definition installs this tree into every bootable image (`os/image/mkosi.conf.d/60-session`), and the program arrives as a development system extension (`opendap deploy`).

| Path | Purpose |
|---|---|
| `usr/lib/systemd/system/blackbird-statusled.service` | The device's highest-priority state on the faceplate's LED, from the first moments of boot |
| `usr/lib/systemd/system-preset/60-blackbird-statusled.preset` | Enables it (mkosi applies the presets when it builds the image) |
