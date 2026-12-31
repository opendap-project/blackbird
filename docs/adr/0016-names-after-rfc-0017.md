# ADR 0016: Names after RFC 0017

- **Status:** Accepted (2026-12-31), with [RFC 0017](https://github.com/opendap-project/rfcs/blob/main/text/0017-naming-and-topology.md) §3.
- **Supersedes:** the names (only the names) in [ADR 0002](0002-system-architecture.md), [ADR 0009](0009-unified-capability-permissions.md), [ADR 0010](0010-data-before-ui.md), [ADR 0012](0012-shell-process-model-and-system-layers.md), [ADR 0013](0013-hardware-support-layers.md), [ADR 0014](0014-composition-and-test-levels.md) and [ADR 0015](0015-one-input-model-with-the-host.md). What those ADRs decide is unchanged.

## Context

These ADRs were written before RFC 0017. They name the device's software after the project: `odap-*` binaries and units, `opendap-*` crates, `org.opendap.*` interfaces, the `odap` session user, `/run/opendap/`, and test levels written `L0` to `L4`. RFC 0017 §3 names it after the platform it belongs to, Blackbird OS.

An ADR's body is never rewritten, so the old names stay in those files. This ADR gives the name to use for each one.

## Decision

1. **Read the earlier ADRs through this table.** The specifications, and any new ADR, use the right-hand column.

   | Kind | Name in the earlier ADRs | Name now |
   |---|---|---|
   | The composer (crate, binary, unit, PAM service) | `odap-shell`, then `odap-composer` (ADR 0012, 0014) | `blackbird-composer`; binary `/usr/lib/blackbird/composer`; `blackbird-composer.service`; PAM `blackbird-composer` |
   | The product host | `odap-product` (ADR 0012) | `blackbird-apps-player`; binary `/usr/lib/blackbird/player` |
   | Internal daemons | `odap-voice` (ADR 0012), `odap-peers`, `odap-keystore` (ADR 0009), `odap-input` | `/usr/lib/blackbird/voice`, `/usr/lib/blackbird/peers`, `/usr/lib/blackbird/keystore`, `/usr/lib/blackbird/input` |
   | Units | `odap-<module>.service`, `odap-<module>.socket` | `blackbird-<module>.service`, `blackbird-<module>.socket` |
   | Wayland protocol | `odap-activity-v1` (ADR 0012) | `blackbird-activity-v1` |
   | Bus and reverse-DNS names | `org.opendap.*` (ADR 0002, 0009, 0010, 0012, 0013): `org.opendap.a11y.Tree`, `org.opendap.system.Grants`, `org.opendap.device.Capabilities`, `org.opendap.hw.*`, `org.opendap.provider.*` | `cc.opendap.Blackbird.<Module>`: `cc.opendap.Blackbird.A11y.Tree`, `cc.opendap.Blackbird.System.Grants`, `cc.opendap.Blackbird.Device.Capabilities`, `cc.opendap.Blackbird.Hw.*`, `cc.opendap.Blackbird.Provider.*` |
   | Session user and group | `odap` (ADR 0002) | `blackbird` |
   | Runtime and state paths | `/run/opendap/<module>/`, `/var/lib/odap` | `/run/blackbird/<module>/`, `/var/lib/blackbird` |
   | Run-time environment variables | `ODAP_*` read by the OS | `BLACKBIRD_*` |
   | Crates | `opendap-input`, `-layout`, `-media`, `-motion`, `-forms` (ADR 0014, 0015), `opendap-device`, `opendap-bus-model` (ADR 0015) | `blackbird-ui-input`, `blackbird-ui-layout`, `blackbird-ui-media`, `blackbird-ui-motion`, `blackbird-ui-forms`, `blackbird-device`, `blackbird-bus-model` |
   | The host's crates | `opendap-model` (ADR 0015) | `opendap-host-model` |
   | The emulator's command | `odap-vdev` (ADR 0014) | `opendap emulator` |
   | Test levels | `L0` to `L4`, `L3m` (ADR 0014) | `T0` to `T4`, `T3m` |

2. **Specifications follow the table now; code follows it at its cutover.** Where a running image still carries an old name, the specification names the new one and the image's code adopts it in one change with its rebuild. Until then:
   - the emulator's command is still `odap-vdev`, and specifications that tell a person what to type keep that name;
   - the verification matrices keep `L0` to `L4` in their data until their tools read the new letters.
3. **Names that stay.** `opendap` and `odap` remain where RFC 0017 keeps them: the brand, the `opendap` CLI, the OpenDAP Protocol's DNS-SD service type and URI scheme, cross-domain schemas (`opendap.<kind>/vN`), host paths under `~/.local/share/opendap/` and `~/.config/opendap/`, and the maintainers' `ODAP_*` variables.

## Consequences

- One place answers "what is this called now" for every older ADR, and no ADR body is edited.
- Each superseded ADR gets one line under its title pointing here.
- A later rename adds a row here, or a new ADR that supersedes this one.
