#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Blackbird UI's benchmarks against their time budgets (budgets.toml): each criterion benchmark's mean, from
its last run's estimates, must stay within its share of a frame.

  testing/benches/budgets.py --check            the budgets are valid and name only existing benchmarks
  cargo bench -p CRATE --bench NAME             run benchmarks (criterion writes target/criterion/)
  testing/benches/budgets.py [--out DIR]        compare every benchmark with its budget, write
                                                DIR/check-result.json (opendap.check-result/v1); exit 1 when
                                                one is over its budget or has no result

The benchmark ids come from the sources (`bench_function("<id>"`), so a benchmark nobody ran is reported,
never skipped silently.
"""

import argparse
import datetime
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BUDGETS = Path(__file__).resolve().parent / "budgets.toml"
SCHEMA = "blackbird.bench-budgets/v1"
BENCH = re.compile(r'bench_function\(\s*"([^"]+)"')


def bench_ids(root=ROOT):
    """{id: source path} of every benchmark in the root's benches/ folders."""
    ids = {}
    for src in sorted(root.glob("*/*/benches/*.rs")) + sorted(root.glob("*/benches/*.rs")):
        for m in BENCH.finditer(src.read_text()):
            ids[m.group(1)] = src.relative_to(root).as_posix()
    return ids


def load(text):
    """(frame_ns, default_share, {id: share}) of a budgets.toml text; raises ValueError when invalid."""
    data = tomllib.loads(text)
    unknown = set(data) - {"schema", "frame_ns", "default_share", "bench"}
    if data.get("schema") != SCHEMA or unknown:
        raise ValueError(f"not {SCHEMA}" + (f": unknown keys {sorted(unknown)}" if unknown else ""))
    frame, share = data.get("frame_ns"), data.get("default_share")
    if not isinstance(frame, int) or frame <= 0 or not isinstance(share, float) or not 0 < share <= 1:
        raise ValueError("frame_ns must be a positive integer and default_share in (0, 1]")
    shares = {}
    for b in data.get("bench", []):
        if set(b) != {"id", "share"} or not 0 < b["share"] <= 1 or b["id"] in shares:
            raise ValueError(f"bad [[bench]] {b}")
        shares[b["id"]] = b["share"]
    return frame, share, shares


def check(text, ids):
    """What is wrong with the budgets against the benchmark ids (an empty list when nothing)."""
    try:
        _, _, shares = load(text)
    except (ValueError, tomllib.TOMLDecodeError) as e:
        return [str(e)]
    return [f"[[bench]] {i}: no such benchmark" for i in sorted(set(shares) - set(ids))]


def measured(criterion_dir):
    """{id: mean ns} of the last run of every benchmark criterion recorded."""
    out = {}
    for bench in criterion_dir.glob("*/new/benchmark.json"):
        est = bench.parent / "estimates.json"
        if est.exists():
            out[json.loads(bench.read_text())["full_id"]] = json.loads(est.read_text())["mean"]["point_estimate"]
    return out


def results(ids, means, frame, share, shares):
    """One opendap.check-result/v1 result per benchmark."""
    out = []
    for i, src in sorted(ids.items()):
        limit = round(frame * shares.get(i, share), 1)
        base = {"id": f"bench/{i}", "level": "V2", "unit": "ns", "limit": limit, "location": {"path": src}}
        if i not in means:
            out.append({**base, "verdict": "error", "message": "no result: run its cargo bench first"})
            continue
        value = round(means[i], 3)
        over = value > limit
        out.append({**base, "verdict": "fail" if over else "pass", "value": value,
                    "margin": round((limit - value) / limit, 4),
                    "message": f"mean {value} ns {'over' if over else 'within'} its budget of {limit} ns"})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="validate budgets.toml against the benchmarks; run nothing")
    ap.add_argument("--criterion", type=Path, default=ROOT / "target/criterion")
    ap.add_argument("--out", type=Path, default=ROOT / "target/bench-budgets")
    a = ap.parse_args(argv)
    ids, text = bench_ids(), BUDGETS.read_text()
    problems = check(text, ids)
    for p in problems:
        print(f"budgets.toml: {p}", file=sys.stderr)
    if problems or a.check:
        return 1 if problems else 0
    frame, share, shares = load(text)
    res = results(ids, measured(a.criterion), frame, share, shares)
    for r in res:
        print(f"{r['verdict']:5} {r['id']}: {r['message']}")
    a.out.mkdir(parents=True, exist_ok=True)
    doc = {
        "schema": "opendap.check-result/v1",
        "tool": {"name": "blackbird testing/benches/budgets.py"},
        "subject": {"repo": "blackbird", "path": "ui"},
        "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "results": res,
    }
    (a.out / "check-result.json").write_text(json.dumps(doc, indent=2) + "\n")
    return 1 if any(r["verdict"] != "pass" for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
