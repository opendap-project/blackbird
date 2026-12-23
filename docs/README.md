# Documentation

| Folder | Contents |
|---|---|
| [`requirements/`](requirements/) | What this project must achieve. Each requirement has an ID, a priority (**must** / **should**) and a status. Their source is [`requirements.toml`](requirements/requirements.toml); the README is rendered from it with `odw req render`. |
| [`specs/`](specs/) | Specifications that span the system: the [OS architecture](specs/os-architecture.md), the [Rust crate architecture](https://github.com/opendap-project/workspace/blob/main/docs/specs/rust-crate-architecture.md) (in the workspace repository: it spans every Rust repository), [user-facing conventions](specs/user-facing-conventions.md). Each part's own specification sits in its folder: the [composer and UI runtime](../composer/docs/specs/composer-and-ui-runtime.md), [input events](../ui/docs/specs/input-events.md), [hardware support](../device/docs/specs/hardware-support.md), [audio profiles](../services/audio/docs/specs/audio-profiles.md), and the OS Shell's [drafts](../shell/docs/specs/drafts.md) and [devices and sync](../shell/docs/specs/devices-and-sync.md). |
| [`verification/`](verification/) | What was verified and how: the [combinatorial matrix of the composer's primitives](verification/primitives-matrix.md), one case per row with its evidence, rendered from `primitives-matrix.toml` (`opendap.verification/v1`) by `odw verify render`. |
| [`adr/`](adr/) | Architecture Decision Records: decisions already taken, with their context. A decision can be superseded by a later ADR. |

Only information confirmed by the maintainers is recorded here. Earlier experiments are not a source.

**Requirement status:** *Confirmed* (agreed, build on it) · *Draft* (agreed intent, wording or detail still open).
**ADR status:** *Accepted* · *Proposed* (direction agreed, not final) · *Superseded*.
