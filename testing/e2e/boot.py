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
import time
from pathlib import Path

import png

ROOT = Path(__file__).resolve().parents[2]
# The emulator's own tool, in this checkout: the activity is its command (ui activity), run by path, not through
# the CLI, which finds the plugin only on PATH.
TOOL = ROOT / "emulator/runner/bin/opendap-emulator"
# The host CLI's deploy (host cli/docs/specs/opendap-cli.md §5): cross-builds the Cargo workspace's crates of
# the extension and installs them on the running virtual T1 as opendap-dev-system, restarting their units.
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


# How long the activity may take to be on screen once the composer restarted with it (seconds): the
# composer's splash screen stays until the activity's first frame, and for its minimum when the boot UI
# did not show it first (blackbird-ui-splash: 5 s, then a 320 ms fade).
ON_SCREEN_TIMEOUT = 60
# The band under the status bar that the splash screen leaves as plain background and every screen of
# the activity draws on (its header): display rows, top and bottom.
SPLASH_BAND = (28, 150)


def splash(img, bg):
    """Whether the display shows the splash screen: the band under the status bar is plain background
    (`--bg`), where any screen draws its header."""
    y0, y1 = SPLASH_BAND
    return png.share(png.Image(img.width, y1 - y0, img.channels, img.rows[y0:y1]), bg, (3, 3, 3)) > 0.99


def wait_on_screen(capture, bg, timeout=ON_SCREEN_TIMEOUT, clock=time.monotonic):
    """Waits until the activity is on screen after the composer's restart: the display is lit (not the
    black of a hand-over), no longer the splash screen, and the same in two captures in a row (the
    splash's fade over). `capture()` returns the display's pixels, spaced by its own settle time.
    Returns None, or what failed once `timeout` seconds went by."""
    end, last = clock() + timeout, None
    while clock() < end:
        img = capture()
        shown = 1 - png.share(img, (0, 0, 0), (8, 8, 8)) > 0.2 and not splash(img, bg)
        if shown and last is not None and img.rows == last.rows:
            return None
        last = img if shown else None
    return f"the activity was not on screen {timeout} s after the composer's restart"


def teardown(inst, model, started, activity_set=True):
    """Puts back what the run changed: the product on screen (when the run put the activity there), and the
    device stopped if the run started it."""
    try:
        if activity_set:
            activity(model, "off")
    finally:
        if started:
            inst.stop()
