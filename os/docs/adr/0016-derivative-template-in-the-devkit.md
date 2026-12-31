# ADR 0016: The reference derivative becomes a developer template

- **Status:** Accepted
- **Date:** 2026-12-31
- **Basis:** OS-028
- **Amends:** [ADR 0012](0012-derivable-image-definition.md), "`examples/derivative/` is the reference and is built when the image definition changes"

## Context

ADR 0012 made the image definition derivable and kept the reference derivative in this module as `examples/derivative/`, which includes the image definition by a fixed relative path (`Include=../../image`). People who build a derivative are developers: they work from the OpenDAP Developer Kit, outside a maintainer's checkout, and build images with the developer command `opendap image build`.

## Decision

- The reference derivative is a template of the OpenDAP Developer Kit (`templates/derivative`). The path to the included image definition is a template variable, filled with the released image definition, never a path relative to this module.
- The template builds with `opendap image build`, and building it is a release check of the blackbird repository.
- Until that template exists in the OpenDAP Developer Kit, `os/examples/derivative/` stays the reference.
- The rest of ADR 0012 stands: the system's identity in `image/mkosi.env`, and the include order a derivative follows.

## Consequences

- A derivative never depends on the layout of the blackbird repository.
- `docs/derivatives.md` moves with the template into the guides of the OpenDAP Developer Kit.
