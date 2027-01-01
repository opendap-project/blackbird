# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""The boot assertion the release stage runs before the scenarios (run.py --boot): the virtual device boots
the built image, the system reaches `running` with no failed unit, and the composer is active; then the UI
primitives activity is put on screen for the scenarios, and everything is put back afterwards (the activity
off, the device stopped if this run started it)."""

import subprocess
import sys
from pathlib import Path

# The emulator's own tool, in this checkout: the activity is its command (opendap emulator ui activity).
TOOL = Path(__file__).resolve().parents[2] / "emulator/runner/bin/opendap-emulator"
# How long the management link and the system may take to come up (seconds): a cold boot of the disk image
# under QEMU's emulation takes about a minute on the reference host; twice that before it counts as failed.
SSH_TIMEOUT = 180
ACTIVITY = "ui-primitives"


def assert_boot(inst, timeout=SSH_TIMEOUT):
    """Starts `inst` when it is not running and checks its boot. Returns (started, failures)."""
    started = False
    if not inst.pid():
        inst.start()
        started = True
    if not inst.wait_ssh(timeout):
        return started, [f"the management link did not answer within {timeout} s"]
    failures = []
    state = inst.ssh(f"timeout {timeout} systemctl is-system-running --wait", check=False).stdout.strip()
    if state != "running":
        failed = inst.ssh("systemctl --failed --no-legend --plain | cut -d' ' -f1", check=False).stdout.split()
        failures.append(f"system state {state or 'unknown'}" + (f"; failed units: {', '.join(failed)}" if failed else ""))
    composer = inst.ssh("systemctl is-active blackbird-composer", check=False).stdout.strip()
    if composer != "active":
        failures.append(f"blackbird-composer is {composer or 'unknown'}")
    return started, failures


def activity(model, name):
    """Puts the composer's activity `name` on screen (or `off`), through the emulator's command."""
    subprocess.run([sys.executable, str(TOOL), "--model", model, "ui", "activity", name],
                   check=True, stdout=subprocess.DEVNULL)


def teardown(inst, model, started, activity_set=True):
    """Puts back what the run changed: the product on screen (when the run put the activity there), and the
    device stopped if the run started it."""
    try:
        if activity_set:
            activity(model, "off")
    finally:
        if started:
            inst.stop()
