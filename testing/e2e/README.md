# End-to-end scenarios (L3)

The composer's primitives driven on the virtual T1 as a person drives them, and checked on what its display shows ([ADR 0014](../../docs/adr/0014-composition-and-test-levels.md), level L3). Each scenario names the cases of the [primitives matrix](../../composer/verification/matrix.md) it covers; a case seen only by hand (`L3m`) becomes `L3` once a scenario here runs it again on demand.

## Running

The virtual T1 running, with the UI primitives activity on screen (`opendap emulator` with `emulator/runner/bin` on `PATH`, see the [emulator](../../emulator/README.md); or that executable by path):

```sh
opendap emulator start
opendap emulator ui activity ui-primitives
testing/e2e/run.py                       # every scenario
testing/e2e/run.py --only keyboard       # one or a few
```

Each run prints one line per scenario (`ok` or `FAIL`, the matrix cases, the time) and what failed, saves every capture in `--out` (default `target/e2e/`) with `report.json` and `check-result.json` (`opendap.check-result/v1`: one result per scenario, id `e2e/<scenario>`, level V3, which `odw verify collect` joins into the primitives matrix), and exits 1 when a scenario failed.

The scenarios check what the product draws (a frosted scrim, an icon in its colour, a hidden ring), and the debug UI mode, off by default on a product, redraws all of it as a blueprint; the virtual board turns it on by default. So a run turns the mode off through its switch, `/run/blackbird/debug/ui`, and puts the switch back as it found it at the end (removed when there was none, so the board's default holds again); the `blueprint` scenario turns it on and off itself. The first scenario starts once the activity is on screen: the display lit, no longer the composer's splash screen (whose band under the status bar is plain background, where every screen draws its header), and the same in two captures in a row; after `--boot` the composer has just restarted with the activity, and its splash screen stays until the activity's first frame. Past 60 s every scenario fails as not run.

Before a release, `odw check --stage release` runs them with `--boot --json`: the run starts the virtual T1 when it is not running and checks that the image boots (result `e2e/boot`: the management link answers, the system reaches `running` with no failed unit, the system's development extension deploys from this checkout with the host CLI's `opendap deploy --extension system`, since the image carries no composer, and `blackbird-composer` is then active), puts the activity on screen, runs every scenario, then puts the product back and stops the device it started; the check-result goes to stdout.

## How it works

| File | Purpose |
|---|---|
| `device.py` | The device as a scenario sees it: the controls by role, touch, the display, `ssh`, over one QMP connection and the emulator's own library (found through `tokens.py`) |
| `tokens.py` | Other repositories' checkouts (`ODAP_<NAME>_DIR` or the workspace's `repos.tsv`), and the design tokens the scenarios look for on the display (the focus ring's colour), read from Blackbird UI's published `export/css/tokens.css`; `test_tokens.py` checks them |
| `png.py` | The display's captures read with the standard library only, and where a colour sits in them (the focus ring is the focus token's colour) |
| `scenarios/` | The scenarios, each a function that returns what failed, one module per family (`navigation`, `display`, `controls`, `system`, and the helpers in `common`), and `ALL` in `__init__.py`: their order and the matrix cases each covers; `test_scenarios.py` checks, without a device, that `ALL` lists each once |
| `boot.py` | The release stage's boot assertion, the wait for the activity on screen, and what it puts back; `test_boot.py` checks them against a fake device and synthetic displays |
| `run.py` | Runs them and reports |

What a scenario checks is what the display shows (the ring's place, the share of the display lit or drawn as a blueprint), never the code's state: the same evidence a person verifying by hand would take.

## Benchmark budgets

Blackbird UI's benchmarks (`ui/*/benches/`, criterion) each have a time budget: a share of one frame at 60 fps (T1-056), kept in [`../benches/budgets.toml`](../benches/budgets.toml), a tooling threshold on the host until the T1 runs the same benchmarks. After `cargo bench -p CRATE --bench NAME`, `testing/benches/budgets.py` compares every benchmark's mean with its budget, writes `target/bench-budgets/check-result.json` (`opendap.check-result/v1`, id `bench/<id>`) and exits 1 when one is over or was not run. Its `--check` (pre-commit) only validates the budgets against the benchmarks the sources define.
