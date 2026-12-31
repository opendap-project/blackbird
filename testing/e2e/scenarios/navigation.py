# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Scenarios of focus navigation, the keyboard, first touches and turns."""

import time

import png
from device import SCREENS
from .common import LONG, ambient, inside, same, still


def nav_entry(d):
    """nav-entry-20: every screen opens with the focus on its first element or its primary action,
    the ring on screen."""
    bad = []
    for s in SCREENS:
        d.open_screen(s)
        r = d.ring(f"entry-{s}")
        if not inside(r, d.size):
            bad.append(f"{s}: ring {r}")
    return bad


def nav_ends(d, screens=SCREENS):
    """nav-ends, nav-ends-fast: Volume past either end of a screen stays there, at a person's pace
    and at 30 ms apart."""
    bad = []
    for s in screens:
        d.open_screen(s)
        moving = ambient(d, f"ends-{s}")
        for key, end in (("volume-down", "end"), ("volume-up", "start")):
            if s in LONG:
                d.press(key)  # into the list, if the focus is not there yet
                d.jump(end)
            # The end is where a key changes nothing on screen: the ring alone can stay put while
            # the focus moves (a list that brings each item to the same place as it scrolls).
            img = d.capture(f"ends-{s}-{end}-0")
            shot = still(img, png.bounds(img, (255, 135, 77), (14, 22, 26)))
            # Two presses in a row that change nothing: one alone may only have been slow to draw
            # (a virtual list loading its pages).
            unchanged = 0
            for i in range(60):
                d.press(key)
                img = d.capture(f"ends-{s}-{end}", settle=0.5)
                prev, shot = shot, still(img, png.bounds(img, (255, 135, 77), (14, 22, 26)))
                unchanged = unchanged + 1 if same(shot, prev, moving) else 0
                if unchanged == 2:
                    break
            else:
                # Not reached by walking (a list of 100 000 rows): nothing to check here; its ends
                # are covered below this level (opendap-layout's focus, the interface tests).
                print(f"     {s} {end}: not reached in 60 presses, not checked here")
                continue
            r = d.ring(f"ends-{s}-{end}", settle=0)
            d.press(key, times=4, gap=0.03, hold=0.02)
            after = d.ring(f"ends-{s}-{end}-fast", settle=0.6)
            if after != r:
                bad.append(f"{s} {end}: {r} → {after} past the {end}")
    return bad


def hidden_first_key(d):
    """nav-hidden-action: a touch on bare ground hides the ring; the first key only shows where the
    focus is, on the element it was on."""
    d.open_screen("Controls")
    before = d.ring("hidden-before")
    d.tap(290, 95)  # bare ground: beside the first group's caption
    hidden = d.ring("hidden-after-touch")
    d.press("volume-down")
    shown = d.ring("hidden-first-key")
    bad = []
    if hidden is not None:
        bad.append(f"a touch left the ring at {hidden}")
    if shown != before:
        bad.append(f"the first key moved the focus: {before} → {shown}")
    return bad


def keyboard(d):
    """kb-layout, kb-dismiss, nav-fields-hidden: a tap on a field opens the keyboard with the field
    above it and the ring hidden; the first key only shows the ring on that field; back closes the
    keyboard and keeps the focus there."""
    d.open_screen("Keyboard")
    entry = d.ring("kb-entry")
    if entry is None:
        return ["no focus on entry"]
    cx, cy = (entry[0] + entry[2]) // 2, (entry[1] + entry[3]) // 2
    d.tap(cx, cy)
    open_img = d.capture("kb-open")
    bad = []
    hidden = png.bounds(open_img, (255, 135, 77), (14, 22, 26))
    if hidden is not None:
        bad.append(f"the ring shows after a touch: {hidden}")
    d.press("volume-down")
    shown = d.ring("kb-first-key")
    if shown is None or abs(shown[1] - entry[1]) > 160 or shown[3] > d.size[1]:
        bad.append(f"the first key did not show the ring on the field: {shown} (entry {entry})")
    d.keyboard("esc")
    closed = d.ring("kb-closed")
    if closed is None:
        bad.append("back lost the focus")
    return bad


# Surfaces a touch drives, each with a gesture that changes what it shows: (screen, gesture, region
# of the display that must change). Coordinates in display pixels.
TOUCH_SURFACES = [
    ("Arena", ("swipe", 160, 360, 160, 300), (16, 260, 304, 430)),       # nested areas
    ("Transitions", ("swipe", 260, 150, 60, 150), (16, 100, 304, 200)),  # the pager
    ("Spaces", ("swipe", 160, 300, 160, 220), (16, 120, 304, 400)),      # a list under its pan
    ("Navigation", ("tap", 120, 300, 0, 0), (16, 250, 304, 350)),        # an album on the shelf
    ("Media", ("swipe", 160, 200, 260, 200), (16, 100, 304, 300)),       # the spring
]


def first_touch(d):
    """The first touch after the buttons: on every surface a touch drives, the ring hides and the
    gesture acts (a stop that took the press for its focus left the ring shown and moved nothing)."""
    bad = []
    for screen, g, (x0, y0, x1, y1) in TOUCH_SURFACES:
        d.open_screen(screen)
        before = d.capture(f"first-{screen}-before", settle=0.6)
        if g[0] == "swipe":
            d.swipe(*g[1:], ms=300)
        else:
            d.tap(g[1], g[2])
        after = d.capture(f"first-{screen}-after", settle=0.8)
        ring = png.bounds(after, (255, 135, 77), (14, 22, 26))
        changed = sum(before.rows[y][x0 * before.channels:x1 * before.channels] != after.rows[y][x0 * after.channels:x1 * after.channels] for y in range(y0, y1))
        if ring is not None:
            bad.append(f"{screen}: the ring still shows at {ring}")
        if changed < 4:
            bad.append(f"{screen}: the gesture moved nothing ({changed} rows changed)")
    return bad


def turns(d):
    """turns-dial: turning the dial moves its needle and counts the turn; dragging the strip moves
    its marker."""
    import math
    d.open_screen("Turns")
    w, h = d.size
    before = d.capture("turns-0", settle=0.6)
    cx, cy, r = 63, 171, 30
    d.q.pointer(cx, cy - r, w, h)
    d.q.pointer(cx, cy - r, w, h, True)
    for i in range(1, 21):
        time.sleep(0.03)
        a = math.radians(i * 9)
        d.q.pointer(int(cx + r * math.sin(a)), int(cy - r * math.cos(a)), w, h)
    d.q.pointer(cx, cy + r, w, h, False)
    dial = d.capture("turns-dial", settle=0.6)
    d.swipe(30, 274, 200, 274, ms=400)
    strip = d.capture("turns-strip", settle=0.6)
    changed = lambda a, b, y0, y1: sum(a.rows[y] != b.rows[y] for y in range(y0, y1))
    bad = []
    if changed(before, dial, 124, 218) < 10:
        bad.append("the dial did not turn")
    if changed(dial, strip, 260, 290) < 4:
        bad.append("the strip's marker did not move")
    return bad
