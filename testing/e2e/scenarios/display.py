# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Scenarios of the display: waking, off with focus, blueprint, scrims, reduced motion, layers."""

import time

import png
from .common import BLACK, same, sharpness, still


def display_wake(d):
    """disp-wake: Main turns the display off; a double tap turns it on again."""
    d.press("main")
    time.sleep(1.0)
    off = d.capture("wake-off")
    dark = png.share(off, BLACK, (8, 8, 8))
    for _ in range(2):
        d.tap(160, 240, hold=0.04, after=0.12)
    time.sleep(1.0)
    on = d.capture("wake-on")
    lit = 1 - png.share(on, BLACK, (8, 8, 8))
    bad = []
    if dark < 0.98:
        bad.append(f"Main left {1 - dark:.0%} of the display lit")
    if lit < 0.2:
        bad.append(f"a double tap did not wake it ({lit:.0%} lit)")
    return bad


def display_off_focus(d):
    """sem-display-off, nav-stop-display-off, nav-modal-display-off: with the display off the
    buttons are play/pause and the volume, never the focus; off and on, the focus is where it was
    (a range on its knob), a stop engaged is released to the stop, an open dialog stays with its
    focus."""
    def off_on(presses=0):
        d.press("main")
        time.sleep(0.8)
        if presses:
            d.press("volume-down", presses, gap=0.6)  # apart: steps, not a double press
            d.press("action")
        d.tap(160, 240, hold=0.04, after=0.12)
        d.tap(160, 240, hold=0.04, after=0.12)
        time.sleep(1)
    bad = []
    d.open_screen("Controls")
    d.press("volume-down", 2)  # the range's high knob
    before = d.ring("doff-range-0")
    steps = d.ssh("journalctl -t composer --no-pager | grep -c 'volume step'").strip()
    off_on(3)
    after = d.ring("doff-range-1")
    steps_after = d.ssh("journalctl -t composer --no-pager | grep -c 'volume step'").strip()
    if after != before:
        bad.append(f"off and on, the focus moved: {before} -> {after}")
    if int(steps_after or 0) - int(steps or 0) != 3:
        bad.append(f"the volume took {int(steps_after or 0) - int(steps or 0)} steps, not 3")
    d.open_screen("Navigation")
    d.press("volume-down", 4)
    d.press("action")  # into the shelf
    d.press("volume-down", 2)
    stop = d.ring("doff-stop-0")
    off_on()
    released = d.ring("doff-stop-1")
    if released is None or released == stop or released[2] - released[0] < 200:
        bad.append(f"the shelf was not released to its stop: {stop} -> {released}")
    d.open_screen("Layers")
    d.tap(160, 436)  # Open a dialog
    time.sleep(0.6)
    d.press("volume-down")
    modal = d.ring("doff-modal-0")
    off_on()
    if d.ring("doff-modal-1") != modal:
        bad.append("the dialog or its focus did not stay")
    d.keyboard("esc")
    return bad


def blueprint(d):
    """vis-noblueprint, life-blueprint: the debug UI mode switches in place, without a restart, and
    off leaves no blueprint on screen."""
    def blue(img):
        n = 0
        for y in range(0, img.height, 2):
            for x in range(0, img.width, 2):
                r, g, b = img.pixel(x, y)
                n += b > r + 40 and b > g + 10
        return n / ((img.height // 2) * (img.width // 2))
    was = d.ssh("cat /run/blackbird/debug/ui 2>/dev/null").strip()
    d.ssh("echo 1 > /run/blackbird/debug/ui")
    on = blue(d.capture("blueprint-on", settle=1.0))
    d.ssh("echo 0 > /run/blackbird/debug/ui")
    off = blue(d.capture("blueprint-off", settle=1.0))
    d.ssh(f"echo {was or 1} > /run/blackbird/debug/ui")
    bad = []
    if on < 0.3:
        bad.append(f"on: only {on:.0%} of the display reads as blueprint")
    if off > 0.02:
        bad.append(f"off: {off:.0%} still reads as blueprint")
    return bad


def scrim_variants(d):
    """blur-reduce-tr, blur-blueprint: a dialog's scrim is frosted by default; with reduce
    transparency it is a solid tint (every pixel under it is the screen's own, darkened by the
    tint's alpha: nothing blurred); in blueprint it is hatched (vertical lines every 16 px)."""
    alpha = 0xB8 / 255  # the scrim's tint (#000000b8)
    band = (400, 470)   # below the dialog, over the screen's own content

    def dialog(tag):
        d.open_screen("Layers")
        before = d.capture(tag + "-before", settle=0.5)
        d.tap(160, 436)  # Open a dialog
        after = d.capture(tag + "-dialog", settle=0.9)
        d.keyboard("esc")
        time.sleep(0.5)
        return before, after

    def tint_error(before, after):
        # Mean distance from a plain tint over the same pixels, in 0–255 levels.
        n, total = 0, 0
        for y in range(*band):
            for x in range(0, before.width, 2):
                for b, a in zip(before.pixel(x, y), after.pixel(x, y)):
                    total += abs(a - b * (1 - alpha))
                    n += 1
        return total / n

    def hatch(img):
        # Columns' brightness folded on 16 px: a hatch makes one phase stand out.
        cols = [0.0] * img.width
        for y in range(*band):
            for x in range(img.width):
                cols[x] += sum(img.pixel(x, y))
        phases = [sum(cols[x] for x in range(k, img.width, 16)) / len(range(k, img.width, 16)) for k in range(16)]
        rest = sorted(phases)[:-1]
        return max(phases) / (sum(rest) / len(rest))

    bad = []
    frost = tint_error(*dialog("scrim-frost"))
    d.open_screen("Calibration")
    d.tap(160, 245)  # Reduce transparency on
    try:
        solid = tint_error(*dialog("scrim-solid"))
    finally:
        d.open_screen("Calibration")
        d.tap(160, 245)  # off again
    if solid > 3:
        bad.append(f"reduce transparency: the scrim is not a plain tint (off by {solid:.1f} levels)")
    if frost < 3 * max(solid, 1):
        bad.append(f"frosted and solid look alike ({frost:.1f} against {solid:.1f} levels)")
    was = d.ssh("cat /run/blackbird/debug/ui 2>/dev/null").strip()
    d.ssh("echo 1 > /run/blackbird/debug/ui")
    try:
        before, after = dialog("scrim-blueprint")
    finally:
        d.ssh(f"echo {was or 0} > /run/blackbird/debug/ui")
    h_before, h_after = hatch(before), hatch(after)
    if h_after < 1.05 or h_after < h_before * 1.03:
        bad.append(f"blueprint: no hatch under the dialog (phase contrast {h_after:.3f}, {h_before:.3f} without it)")
    print(f"     tint error: frost {frost:.1f}, solid {solid:.1f}; hatch {h_before:.3f} -> {h_after:.3f}")
    return bad


def reduce_motion(d):
    """tr-reduce, comp-media-reduce: with reduce motion on (Calibration's switch, standing for the
    system's), a pager turn and a thrown spring land at once: just after the input the display is
    already what it is a second later. The switch is turned off again at the end."""
    w, h = d.size
    d.open_screen("Calibration")
    d.press("volume-down")
    d.press("action")
    bad = []
    try:
        d.open_screen("Transitions")
        d.press("action")
        d.press("volume-up", gap=0, hold=0.03)
        soon = d.capture("reduce-pager-soon", settle=0.03)
        later = d.capture("reduce-pager-later", settle=0.8)
        if soon.rows[90:200] != later.rows[90:200]:
            bad.append("the pager still moved after the turn")
        d.open_screen("Keyboard")
        d.press("volume-down")  # the ring on the first field
        d.press("action", gap=0, hold=0.03)  # Action opens its keyboard
        soon = d.capture("reduce-kb-soon", settle=0.03)
        later = d.capture("reduce-kb-later", settle=0.8)
        if soon.rows[230:480] != later.rows[230:480]:
            bad.append("the keyboard still slid in after it opened")
        d.keyboard("esc")
        d.open_screen("Media")
        d.q.pointer(160, 150, w, h)
        d.q.pointer(160, 150, w, h, True)
        for i in range(1, 8):
            time.sleep(0.03)
            d.q.pointer(160 + i * 12, 150, w, h)
        d.q.pointer(244, 150, w, h, False)
        soon = still(d.capture("reduce-spring-soon", settle=0.05), None, [(244, 150)])
        later = still(d.capture("reduce-spring-later", settle=1.0), None, [(244, 150)])
        # The block's band (still() starts at row 28), without the indicator at the release.
        if soon[0][97:147] != later[0][97:147]:
            bad.append("the spring still moved after the release")
    finally:
        d.open_screen("Calibration")
        d.press("volume-down")
        d.press("action")
    return bad


def layers_touch(d):
    """nav-popover-touch, blur-backdrop: a popover opens over the screen and a tap outside closes it,
    leaving the screen as it was and no ring; a dialog frosts what is behind it and Escape closes
    it."""
    d.open_screen("Layers")
    d.tap(290, 95)  # bare ground: the ring hides
    taps = [(290, 95), (160, 384), (160, 120), (160, 436)]
    base = still(d.capture("lt-base", settle=0.6), None, taps)
    bad = []
    d.tap(160, 384)  # Open a popover
    opened = still(d.capture("lt-pop", settle=0.6), None, taps)
    if same(opened, base, set()):
        bad.append("the popover did not open")
    d.tap(160, 120)  # outside it
    closed = d.capture("lt-pop-closed", settle=0.6)
    if not same(still(closed, None, taps), base, set()):
        bad.append("a tap outside left the screen changed")
    if png.bounds(closed, (255, 135, 77), (14, 22, 26)) is not None:
        bad.append("a tap outside left the ring shown")
    before = sharpness(d.capture("lt-sharp", settle=0.3), 300, 470)
    d.tap(160, 436)  # Open a dialog
    frosted = sharpness(d.capture("lt-dialog", settle=0.8), 300, 470)
    if frosted > before * 0.5:
        bad.append(f"the dialog's backdrop is not frosted (detail {frosted} against {before})")
    d.keyboard("esc")
    if not same(still(d.capture("lt-dialog-closed", settle=0.8), None, taps), base, set()):
        bad.append("Escape did not close the dialog")
    return bad
