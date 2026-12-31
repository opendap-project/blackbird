# Boot UI

> `blackbird-apps-boot` is Blackbird OS's boot UI: the splash screen from the moment the panel appears, the hand-over to the composer with no blank frame, and the cover when the composer stops or crashes. The composer it hands over to is in the [composer spec](../../../../composer/docs/specs/composer.md).

- **Status:** Draft, 2026-10-23. Split out of the composer and UI runtime spec (its §9), unchanged.
- **Builds on:** [ADR 0002](../../../../docs/adr/0002-system-architecture.md) (the orchestrator), [ADR 0012](../../../../docs/adr/0012-shell-process-model-and-system-layers.md), OS-035 (no consoles at boot), T1-051 (resume where the listener left it).
- **Where it lives:** this crate, `apps/boot/` (`src/`: `drm`, the hand-over module, `cover`, `linux`).

## 1. Boot

- **No Plymouth:** it has no documented handover to a compositor like `blackbird-composer`.
- No consoles or text at boot (OS-035): the panel shows only the splash screen, then the UI that boot needs. Consoles exist only in the debug boot mode (`blackbird.debug`).
- U-Boot shows the static logo on the panel if its DSI support allows (**UNVERIFIED** for this panel in U-Boot).
- `blackbird-apps-boot` is the boot UI: started by udev as soon as the panel's DRM device appears, it draws the splash screen (Blackbird UI's vertical lockup, design system §15.4) into a dumb buffer. It is also where the boot-mode menu and updates that block normal use (those needing a reboot) belong; ordinary OTA updates are checked at start and installed in the background, without it.
- Handover: `blackbird-composer.service` runs `blackbird-apps-boot handoff` before it starts; the boot UI drops DRM master without blanking, and the composer's first frame draws the same splash in the same place. The composer keeps it until 5 s after it first appeared (`blackbird-ui-splash::MINIMUM_MS`, a deliberate minimum so the listener sees it), then fades over `--motion-duration-slow` (320 ms) to Now Playing, resumed where the listener left it (T1-051).
- A restart of the composer (an update, a crash) is covered by the boot UI too, without restarting the minimum (the time it first showed stays in `/run/blackbird/boot/splash-shown`), and never during a shutdown.
  - Orderly stop, with no blank frame: before systemd asks the composer to stop, `blackbird-apps-boot cover` starts `blackbird-boot-cover.service`, a unit with no ordering against the composer, so it starts at once. It waits until that boot UI is armed (`/run/blackbird/boot/armed`: display device open, splash screen ready). On SIGTERM the composer drops DRM master with its last frame still on the display, waits until the splash screen replaces it (`/run/blackbird/boot/on-screen`, at most 1 s), then exits. The next composer takes over through the usual hand-over.
  - After a crash, the same command lets the boot UI take the display the crashed composer left.
- `blackbird-apps-boot` is a library with a thin command: `drm` (the card, its mode and the splash screen in a dumb buffer), the hand-over module (the boot directory's files and the hand-over, through a `Host` port: waiting for a file, a live process, a shutdown, starting the cover unit) and `cover`; `linux` is the system's `Host` and the boot UI's run. The hand-over and the cover are tested against a fake run directory and a fake clock.
- Until the orchestrator starts activities (ADR 0002), the composer supervises the product host. When the host exits, the composer restarts it: 250 ms after the first exit, doubling up to 8 s on repeated failures, back to 250 ms once a host has stayed up 30 s. Meanwhile the display keeps the last frame; it does not go black.
- Open: what the screen shows if the product host keeps failing. Today the last frame stays; it should become the recovery UI's state.
- Verified on the virtual T1:
  - Cold boot: black until the splash screen at 1.96 s, the UI once the 5 s minimum has passed.
  - `kill -9` of the product host: the last frame stays and the new host draws within 0.5 s, with the same composer process.
  - `systemctl restart blackbird-composer`: the last frame, then the splash screen with no blank frame in between (31 captures back to back), then the UI, with no second minimum.
  - `kill -9` of the composer: the boot UI's splash screen, then the next composer.
- Screen on to interactive stays within the composer's gate ([composer spec](../../../../composer/docs/specs/composer.md) §5.1).
