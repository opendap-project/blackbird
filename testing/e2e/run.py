#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs the end-to-end scenarios on a running virtual device (ADR 0014, level L3), with the UI
primitives activity on screen (emulator/runner/bin/opendap-emulator ui activity ui-primitives). Prints each scenario's result
and the matrix cases it covers, saves the captures, report.json and check-result.json (an
opendap.check-result/v1 document, one result per scenario, id e2e/<scenario>, level V3, for the
verification matrix to collect) in --out, and exits 1 when one failed.

--boot is the release stage's VM boot assertion (boot.py): it starts the device when it is not running,
checks that the image boots, deploys the system extension from this checkout (opendap deploy
--extension system) and checks the composer (result e2e/boot), puts the activity on screen, runs the scenarios, then
puts the product back and stops the device it started. --json prints the check-result on stdout (the
check.toml step emits it) and the progress on stderr.

  testing/e2e/run.py [--only NAME ...] [--out DIR] [--model MODEL] [--boot] [--json]
"""

import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import boot  # noqa: E402
from device import Device  # noqa: E402
from scenarios import ALL  # noqa: E402

# Never inherit a hook's GIT_* variables (HL-64): under pre-commit, git exports GIT_DIR, GIT_INDEX_FILE and
# others, and the git that names the tested commit would read the repository being committed.
for _k in [k for k in os.environ if k.startswith("GIT_")]:
    del os.environ[_k]


def check_result(report, out, model, commit, generated):
    """The opendap.check-result/v1 document of a run: one result per scenario, id e2e/<scenario>, level V3."""
    return {
        "schema": "opendap.check-result/v1",
        "tool": {"name": "blackbird testing/e2e"},
        "subject": {"repo": "blackbird", "path": "testing/e2e", **({"commit": commit} if commit else {}),
                    "variant": model},
        "generated": generated,
        "results": [
            {
                "id": f"e2e/{r['scenario']}",
                "level": "V3",
                "verdict": "fail" if r["failed"] else "pass",
                "message": "; ".join(r["failed"]) if r["failed"] else f"{r['seconds']} s, as expected",
                "evidence": [str(out.resolve())],
            }
            for r in report
        ],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--only", nargs="*", help="scenarios to run (default: all)")
    p.add_argument("--out", default="target/e2e", help="captures and report (default: target/e2e)")
    p.add_argument("--model", default="virtual-t1")
    p.add_argument("--boot", action="store_true", help="start the device and check its boot first (release stage)")
    p.add_argument("--json", action="store_true", help="print the check-result on stdout, the progress on stderr")
    a = p.parse_args()
    chosen = [s for s in ALL if not a.only or s[0] in a.only]
    if a.only and len(chosen) != len(a.only):
        sys.exit(f"e2e: unknown scenario; known: {', '.join(s[0] for s in ALL)}")
    log = sys.stderr if a.json else sys.stdout
    Path(a.out).mkdir(parents=True, exist_ok=True)
    report, inst, started = [], None, False
    if a.boot:
        entry, inst, started = boot_step(a.model, log)
        report.append(entry)
        if entry["failed"]:
            chosen = []
    try:
        report += scenarios_report(chosen, Device(a.model, Path(a.out)) if chosen else None, log)
    finally:
        if inst:
            boot.teardown(inst, a.model, started, activity_set=not report[0]["failed"])
    return finish(report, a, log)


def boot_step(model, log):
    """The boot assertion (boot.py) as a report entry, scenario `boot`; with the activity on screen when it
    passed. Returns (entry, instance, whether this run started the device)."""
    from blackbird_emulator.instance import Instance  # importable once device.py put the emulator on the path
    inst, started, t = Instance(model), False, time.monotonic()
    try:
        started, failed = boot.assert_boot(inst)
        if not failed:
            boot.activity(model, boot.ACTIVITY)
    except Exception as e:  # a device that cannot start fails the boot; the scenarios then do not run
        failed = [f"{type(e).__name__}: {e}"]
    entry = {"scenario": "boot", "cases": ["boot"], "failed": failed, "seconds": round(time.monotonic() - t, 1)}
    print(f"{'ok  ' if not failed else 'FAIL'} boot {entry['seconds']} s", file=log)
    for f in failed:
        print(f"     {f}", file=log)
    return entry, inst, started


def scenarios_report(chosen, d, log):
    """Runs each chosen scenario on the device `d`: one report entry each, printed as it ends."""
    report = []
    for name, run, cases in chosen:
        t = time.monotonic()
        try:
            failed = run(d)
        except Exception as e:  # a scenario that breaks is a failure, the next ones still run
            failed = [f"{type(e).__name__}: {e}"]
        report.append({"scenario": name, "cases": cases, "failed": failed, "seconds": round(time.monotonic() - t, 1)})
        print(f"{'ok  ' if not failed else 'FAIL'} {name} ({', '.join(cases)}) {report[-1]['seconds']} s", file=log)
        for f in failed:
            print(f"     {f}", file=log)
    return report


def finish(report, a, log):
    """Writes report.json and check-result.json in --out, prints the evidence folder (and the check-result
    under --json); 1 when a scenario failed."""
    (Path(a.out) / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    commit = subprocess.run(["git", "-C", str(Path(__file__).parent), "rev-parse", "--short=12", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    generated = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    result = check_result(report, Path(a.out), a.model, commit, generated)
    (Path(a.out) / "check-result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"evidence: {Path(a.out).resolve()}", file=log)
    if a.json:
        print(json.dumps(result))
    return 1 if any(r["failed"] for r in report) else 0


if __name__ == "__main__":
    sys.exit(main())
