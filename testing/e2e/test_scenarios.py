#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests of the scenarios package without a device: ALL lists every scenario once, by its own name, with the
matrix cases it covers, and the check-result run.py writes follows opendap.check-result/v1's shape."""

import inspect
import os
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402
import scenarios  # noqa: E402
import test_boot  # noqa: E402
from scenarios import common, controls, display, navigation, system  # noqa: E402


class Scenarios(unittest.TestCase):
    def test_all_lists_each_scenario_once_by_its_name(self):
        names = [name for name, _, _ in scenarios.ALL]
        self.assertEqual(len(names), len(set(names)))
        for name, fn, cases in scenarios.ALL:
            self.assertEqual(name, fn.__name__)
            self.assertTrue(cases, name)

    def test_every_scenario_module_function_runs(self):
        listed = {fn for _, fn, _ in scenarios.ALL}
        for module in (controls, display, navigation, system):
            for name, fn in inspect.getmembers(module, inspect.isfunction):
                if fn.__module__ == module.__name__ and list(inspect.signature(fn).parameters) == ["d"]:
                    self.assertIn(fn, listed, f"{module.__name__}.{name} is not in ALL")

    def test_common_holds_no_scenario(self):
        listed = {fn for _, fn, _ in scenarios.ALL}
        self.assertFalse({fn for _, fn in inspect.getmembers(common, inspect.isfunction)} & listed)

    def test_check_result_names_this_root(self):
        report = [{"scenario": "a", "cases": ["c"], "failed": [], "seconds": 1.0},
                  {"scenario": "b", "cases": ["c"], "failed": ["x"], "seconds": 2.0}]
        doc = run.check_result(report, Path("/out"), "virtual-t1", "abcdef1", "2026-12-31T00:00:00Z")
        self.assertEqual(doc["subject"], {"repo": "blackbird", "path": "testing/e2e", "commit": "abcdef1",
                                          "variant": "virtual-t1"})
        self.assertEqual([r["verdict"] for r in doc["results"]], ["pass", "fail"])
        self.assertEqual(doc["results"][1]["message"], "x")

    def test_scenarios_run_with_the_debug_ui_mode_off_and_the_switch_back(self):
        class Fake:
            def __init__(self, switch):
                self.switch, self.seen, self.commands = switch, None, []

            def ssh(self, command):
                self.commands.append(command)
                if command.startswith("cat "):
                    return self.switch or ""
                if "echo 0 >" in command:
                    self.switch = "0"
                elif command.startswith("echo "):
                    self.switch = command.split()[1]
                elif command.startswith("rm -f "):
                    self.switch = None
                return ""

            def capture(self, name, settle):
                return test_boot.screen("activity")  # the activity already on screen

        def scenario(d):
            d.seen = d.switch
            return []

        for before in (None, "0", "1"):
            d = Fake(before)
            with mock.patch.object(run.time, "sleep"), open(os.devnull, "w") as log:
                report = run.scenarios_report([("s", scenario, ["c"])], d, log)
            self.assertEqual(d.seen, "0", "the scenarios see the debug UI mode off")
            self.assertEqual(d.switch, before, "the switch is put back as it was")
            self.assertEqual(report[0]["failed"], [])


if __name__ == "__main__":
    unittest.main()
