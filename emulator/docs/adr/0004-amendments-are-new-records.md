# ADR 0004: ADR 0001 is frozen; later changes are new records

- **Status:** Accepted
- **Date:** 2026-12-31
- **Amends:** [ADR 0001](0001-simulator-window.md), the record itself

## Context

[ADR 0001](0001-simulator-window.md) was changed after it was accepted: its display bullet carries an inline note pointing to [ADR 0002](0002-display-over-dbus.md), and two of its bullets are marked "amended 2026-10-23" (the window drives the device through the use cases of the OpenDAP CLI and OpenDAP Desktop; the sidebar shows the virtual hardware's state, locked while a change is in flight). An accepted record that keeps changing no longer says what was decided when.

## Decision

- ADR 0001 is frozen as it reads on this date, its two 2026-10-23 amendments included: they are part of the accepted decision.
- Every later change to a decision of this module is a new ADR that names what it amends (`Amends`) or supersedes (`Supersedes`), as ADR 0002 and ADR 0003 do. The earlier ADR names it back in its front matter (`Amended by`, or its status); its decision text is never edited again.

## Consequences

- ADR 0001's front matter names the records that amend it.
- What the window does today is the sum of ADR 0001 and the records that amend it, in order.
