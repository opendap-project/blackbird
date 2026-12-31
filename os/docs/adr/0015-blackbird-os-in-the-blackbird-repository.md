# ADR 0015: Blackbird OS is the `os/` module of the blackbird repository

- **Status:** Accepted
- **Date:** 2026-12-31
- **Basis:** one repository per root (RFC [0017](https://github.com/opendap-project/rfcs/blob/main/text/0017-naming-and-topology.md))
- **Amends:** [ADR 0011](0011-blackbird-os.md), "this repository is renamed `blackbird-os`"

## Context

ADR 0011 named the system Blackbird OS and renamed its own repository `blackbird-os`. The image, its user interface, its services and the emulator change together and are released together, and OpenDAP keeps one repository per root: Blackbird OS and its software share the [blackbird](https://github.com/opendap-project/blackbird) repository.

## Decision

- The image definition, its profiles and its releases are the `os/` module of the blackbird repository; there is no `blackbird-os` repository.
- The rest of ADR 0011 stands: the name Blackbird OS, releases identified by version number only, no `VERSION_CODENAME`, and the build identifiers `blackbird-os` (mkosi image ID, outputs, hostname).

## Consequences

- Links to the image definition point to the blackbird repository's `os/` folder.
- A derivative that includes the image definition from a checkout includes `os/image` of the blackbird repository.
