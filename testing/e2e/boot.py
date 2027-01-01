# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""The boot assertion the release stage runs before the scenarios (run.py --boot): the virtual device boots
the built image and the system reaches `running` with no failed unit; the system's development extension is
deployed from this checkout (the image carries no composer: the system arrives as that extension), and the
composer is active; then the UI
primitives activity is put on screen for the scenarios, and everything is put back afterwards (the activity
off, the device stopped if this run started it)."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The emulator's own tool, in this checkout: the activity is its command (ui activity), run by path, not through
# the CLI, which finds the plugin only on PATH.
TOOL = ROOT / "emulator/runner/bin/opendap-emulator"
# The host CLI's deploy (host cli/docs/specs/opendap-cli.md §5): cross-builds the Cargo workspace's crates of
# the extension and installs them on the running virtual T1 as odap-dev-system, restarting their units.
DEPLOY = ["opendap", "deploy", "--extension", "system"]
# How long the composer may take to become active once its unit is restarted (seconds).
COMPOSER_TIMEOUT = 30
# How long the management link and the system may take to come up (seconds): a cold boot of the disk image
# under QEMU's emulation takes about a minute on the reference host; twice that before it counts as failed.
SSH_TIMEOUT = 180
ACTIVITY = "ui-primitives"


def deploy_system():
    """Deploys the system extension from this checkout; its output goes to stderr (stdout carries run.py's
    check-result under --json). Returns None, or what failed."""
    try:
        done = subprocess.run(DEPLOY, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except FileNotFoundError:
        return "deploying the system extension failed: no opendap command on PATH (the host CLI)"
    sys.stderr.write(done.stdout + done.stderr)
    if done.returncode != 0:
        last = (done.stderr.strip() or done.stdout.strip() or "no output").splitlines()[-1]
        return f"deploying the system extension failed (exit {done.returncode}): {last}"
    return None


def assert_boot(inst, timeout=SSH_TIMEOUT, deploy=deploy_system):
    """Starts `inst` when it is not running, checks its boot, deploys the system extension and checks the
    composer. Returns (started, failures)."""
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
        return started, failures
    failed_deploy = deploy()
    if failed_deploy:
        return started, failures + [failed_deploy]
    composer = inst.ssh(f"for i in $(seq {COMPOSER_TIMEOUT}); do systemctl is-active -q blackbird-composer && break; "
                        "sleep 1; done; systemctl is-active blackbird-composer", check=False).stdout.strip()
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
