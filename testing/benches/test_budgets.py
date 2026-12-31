#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests of testing/benches/budgets.py on fixture trees and on the root's own budgets."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import budgets  # noqa: E402

GOOD = 'schema = "blackbird.bench-budgets/v1"\nframe_ns = 1000\ndefault_share = 0.1\n'


class Budgets(unittest.TestCase):
    def test_the_root_budgets_name_existing_benchmarks(self):
        ids = budgets.bench_ids()
        self.assertIn("spring/sample", ids)
        self.assertEqual(budgets.check(budgets.BUDGETS.read_text(), ids), [])

    def test_invalid_budgets_are_refused(self):
        self.assertTrue(budgets.check('schema = "x/v1"', {}))
        self.assertTrue(budgets.check(GOOD + "extra = 1\n", {}))
        self.assertTrue(budgets.check(GOOD.replace("0.1", "2.0"), {}))
        over = GOOD + '[[bench]]\nid = "gone"\nshare = 0.5\n'
        self.assertEqual(budgets.check(over, {"a": "x.rs"}), ["[[bench]] gone: no such benchmark"])

    def test_results_pass_fail_and_missing(self):
        frame, share, shares = budgets.load(GOOD + '[[bench]]\nid = "big"\nshare = 0.5\n')
        ids = {"fast": "a.rs", "slow": "a.rs", "big": "b.rs", "never": "c.rs"}
        res = {r["id"]: r for r in budgets.results(ids, {"fast": 50.0, "slow": 150.0, "big": 400.0},
                                                      frame, share, shares)}
        self.assertEqual(res["bench/fast"]["verdict"], "pass")
        self.assertEqual(res["bench/slow"]["verdict"], "fail")
        self.assertEqual((res["bench/big"]["verdict"], res["bench/big"]["limit"]), ("pass", 500.0))
        self.assertEqual(res["bench/never"]["verdict"], "error")

    def test_measured_reads_criterion_estimates(self):
        with tempfile.TemporaryDirectory() as d:
            new = Path(d) / "spring_sample" / "new"
            new.mkdir(parents=True)
            (new / "benchmark.json").write_text(json.dumps({"full_id": "spring/sample"}))
            (new / "estimates.json").write_text(json.dumps({"mean": {"point_estimate": 1.9}}))
            self.assertEqual(budgets.measured(Path(d)), {"spring/sample": 1.9})

    def test_ids_come_from_the_sources(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "ui" / "x" / "benches"
            src.mkdir(parents=True)
            (src / "x.rs").write_text('c.bench_function(\n    "a/b",\n |b| ());\nc.bench_function("c/d", f);')
            self.assertEqual(budgets.bench_ids(Path(d)), {"a/b": "ui/x/benches/x.rs", "c/d": "ui/x/benches/x.rs"})


if __name__ == "__main__":
    unittest.main()
