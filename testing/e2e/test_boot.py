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


def deployed(calls, failure=None):
    """A stand-in for boot.deploy_system that records the call."""
    def deploy():
        calls.append("deploy")
        return failure
    return deploy


BG = (0x11, 0x13, 0x15)


def screen(kind, w=40, h=200):
    """A display of `kind`: black (a hand-over), splash (plain background under the status bar, the lockup
    below the band), fading (the splash half gone), or a screen of the activity (a header in its band); the
    status bar's clock differs by `kind` too, so only the band can tell them apart."""
    rows = []
    for y in range(h):
        if kind == "black":
            px = (0, 0, 0)
        elif y < boot.SPLASH_BAND[0]:
            px = (200, 200, 200) if y % 5 == 0 else BG  # the status bar's text
        elif kind == "splash":
            px = (240, 240, 240) if y > 170 and y % 3 == 0 else BG
        elif kind == "fading":
            px = (60, 60, 60) if 40 <= y < 60 else BG
        else:
            px = (230, 230, 230) if 40 <= y < 60 else BG  # the header's title
        rows.append(bytes(px) * w)
    return boot.png.Image(w, h, 3, rows)


class Clock:
    """A clock that moves one second per capture."""
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def captures(kinds, clock):
    seq = iter(kinds)

    def capture():
        clock.t += 1
        return screen(next(seq, kinds[-1]))
    return capture


class Boot(unittest.TestCase):
    def test_a_stopped_device_is_started_deployed_and_a_clean_boot_passes(self):
        inst = FakeInstance()
        self.assertEqual(boot.assert_boot(inst, deploy=deployed(inst.calls)), (True, []))
        self.assertEqual(inst.calls, ["start", "deploy"])

    def test_a_running_device_is_checked_as_it_is(self):
        inst = FakeInstance(running=True)
        self.assertEqual(boot.assert_boot(inst, deploy=deployed(inst.calls)), (False, []))
        self.assertEqual(inst.calls, ["deploy"])

    def test_a_failed_deploy_is_its_own_failure_and_the_composer_is_not_judged(self):
        inst = FakeInstance(composer="inactive")
        _, failures = boot.assert_boot(inst, deploy=deployed(inst.calls, "deploying the system extension failed (exit 1): x"))
        self.assertEqual(failures, ["deploying the system extension failed (exit 1): x"])

    def test_a_system_not_running_is_not_deployed_to(self):
        inst = FakeInstance(state="degraded", failed="a.service")
        _, failures = boot.assert_boot(inst, deploy=deployed(inst.calls))
        self.assertEqual(failures, ["system state degraded; failed units: a.service"])
        self.assertNotIn("deploy", inst.calls)

    def test_an_inactive_composer_after_the_deploy_fails(self):
        inst = FakeInstance(composer="failed")
        _, failures = boot.assert_boot(inst, deploy=deployed(inst.calls))
        self.assertEqual(failures, ["blackbird-composer is failed"])

    def test_deploy_runs_the_host_cli_from_this_checkout_and_reports_its_exit(self):
        done = subprocess.CompletedProcess(boot.DEPLOY, 3, stdout="", stderr="building\nerror: no device\n")
        with mock.patch.object(boot.subprocess, "run", return_value=done) as run, mock.patch.object(boot.sys, "stderr"):
            self.assertEqual(boot.deploy_system(), "deploying the system extension failed (exit 3): error: no device")
        self.assertEqual(run.call_args.args[0], ["opendap", "deploy", "--extension", "system"])
        self.assertEqual(run.call_args.kwargs["cwd"], boot.ROOT)
        self.assertNotIn("env", run.call_args.kwargs, "the environment (CARGO_BUILD_JOBS) is inherited")
        with mock.patch.object(boot.subprocess, "run", side_effect=FileNotFoundError):
            self.assertIn("no opendap command", boot.deploy_system())

    def test_no_management_link_fails(self):
        started, failures = boot.assert_boot(FakeInstance(ssh_up=False), timeout=1, deploy=deployed([]))
        self.assertTrue(started)
        self.assertEqual(failures, ["the management link did not answer within 1 s"])

    def test_a_degraded_system_names_its_failed_units(self):
        _, failures = boot.assert_boot(FakeInstance(state="degraded", failed="a.service\nb.service"), deploy=deployed([]))
        self.assertEqual(failures, ["system state degraded; failed units: a.service, b.service"])

    def test_teardown_puts_the_product_back_and_stops_only_what_it_started(self):
        with mock.patch.object(boot, "activity") as act:
            inst = FakeInstance(running=True)
            boot.teardown(inst, "virtual-t1", started=False)
            act.assert_called_once_with("virtual-t1", "off")
            self.assertEqual(inst.calls, [])
            boot.teardown(inst, "virtual-t1", started=True, activity_set=False)
            act.assert_called_once()
            self.assertEqual(inst.calls, ["stop"])

    def test_the_splash_screen_is_told_by_its_plain_band(self):
        self.assertTrue(boot.splash(screen("splash"), BG))
        self.assertFalse(boot.splash(screen("activity"), BG))

    def test_the_wait_ends_once_the_activity_replaced_the_splash_and_holds_still(self):
        clock = Clock()
        kinds = ["black", "splash", "splash", "splash", "fading", "activity", "activity", "splash"]
        self.assertIsNone(boot.wait_on_screen(captures(kinds, clock), BG, timeout=30, clock=clock))
        self.assertEqual(clock.t, 7, "two activity captures in a row, after the fade")

    def test_a_splash_that_stays_or_a_black_display_times_out(self):
        for kind in ("splash", "black"):
            clock = Clock()
            late = boot.wait_on_screen(captures([kind], clock), BG, timeout=10, clock=clock)
            self.assertEqual(late, "the activity was not on screen 10 s after the composer's restart")

    def test_the_tool_is_the_emulators_in_this_checkout(self):
        self.assertTrue(boot.TOOL.is_file())


if __name__ == "__main__":
    unittest.main()
