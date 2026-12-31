# Composer packaging

The files the composer's package installs besides its program, as a tree (`tree/`). Until Blackbird OS packages exist (os ADR 0004), the image definition installs this tree into every bootable image (`os/image/mkosi.conf.d/60-session`), and the program arrives as a development system extension (`opendap deploy`).

| Path | Purpose |
|---|---|
| `usr/lib/systemd/system/blackbird-composer.service` | The session: the composer on the first virtual terminal as the `blackbird` user, in a logind session opened through PAM |
| `usr/lib/systemd/system-preset/60-blackbird-composer.preset` | Enables it (mkosi applies the presets when it builds the image) |
| `etc/pam.d/blackbird-composer` | The PAM service the unit opens its session with (`PAMName=`) |
