#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests of the release stage's boot assertion (boot.py) without a device: a fake instance answers the
management link's commands."""

import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boot  # noqa: E402


class FakeInstance:
    def __init__(self, running=False, ssh_up=True, state="running", composer="active", failed=""):
        self.running, self.ssh_up, self.calls = running, ssh_up, []
        self.answers = {"is-system-running": state, "--failed": failed, "is-active": composer}

    def pid(self):
        return 42 if self.running else None

    def start(self):
        self.calls.append("start")
        self.running = True

    def stop(self):
        self.calls.append("stop")
        self.running = False

    def wait_ssh(self, timeout):
        return self.ssh_up

    def ssh(self, command, check=True):
        out = next(v for k, v in self.answers.items() if k in command)
        return subprocess.CompletedProcess(command, 0, stdout=out + "\n", stderr="")


class Boot(unittest.TestCase):
    def test_a_stopped_device_is_started_and_a_clean_boot_passes(self):
        inst = FakeInstance()
        self.assertEqual(boot.assert_boot(inst), (True, []))
        self.assertEqual(inst.calls, ["start"])

    def test_a_running_device_is_checked_as_it_is(self):
        inst = FakeInstance(running=True)
        self.assertEqual(boot.assert_boot(inst), (False, []))
        self.assertEqual(inst.calls, [])

    def test_no_management_link_fails(self):
        started, failures = boot.assert_boot(FakeInstance(ssh_up=False), timeout=1)
        self.assertTrue(started)
        self.assertEqual(failures, ["the management link did not answer within 1 s"])

    def test_a_degraded_system_names_its_failed_units_and_an_inactive_composer_fails(self):
        _, failures = boot.assert_boot(FakeInstance(state="degraded", failed="a.service\nb.service", composer="failed"))
        self.assertEqual(failures, ["system state degraded; failed units: a.service, b.service",
                                    "blackbird-composer is failed"])

    def test_teardown_puts_the_product_back_and_stops_only_what_it_started(self):
        with mock.patch.object(boot, "activity") as act:
            inst = FakeInstance(running=True)
            boot.teardown(inst, "virtual-t1", started=False)
            act.assert_called_once_with("virtual-t1", "off")
            self.assertEqual(inst.calls, [])
            boot.teardown(inst, "virtual-t1", started=True, activity_set=False)
            act.assert_called_once()
            self.assertEqual(inst.calls, ["stop"])

    def test_the_tool_is_the_emulators_in_this_checkout(self):
        self.assertTrue(boot.TOOL.is_file())


if __name__ == "__main__":
    unittest.main()
