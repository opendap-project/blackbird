# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Scenarios of the physical controls: system combinations, volume buttons, repeat, a hung client."""

import time

import png
from .common import BLACK, same, still


def system_controls(d):
    """ctl-main: Main short turns the display off (and on); Main held opens the power menu; Main +
    Volume − short saves a screenshot; held, it opens the power menu. The menu is closed with
    Volume + (round to Cancel) and Action, never with Main, whose short press there powers off."""
    bad = []
    lit = lambda img: 1 - png.share(img, BLACK, (8, 8, 8))

    def combo(seconds):
        d.q.key(d.controls["main"], True)
        d.q.key(d.controls["volume-down"], True)
        time.sleep(seconds)
        d.q.key(d.controls["volume-down"], False)
        d.q.key(d.controls["main"], False)
        time.sleep(0.6)

    def close_menu():
        d.press("volume-up")  # round to Cancel
        d.press("action")
        time.sleep(0.6)

    d.keyboard("esc")
    d.keyboard("esc")
    home = d.capture("ctl-home", settle=0.6)
    d.press("main")
    time.sleep(0.8)
    if lit(d.capture("ctl-off", settle=0.2)) > 0.02:
        bad.append("Main short did not turn the display off")
    d.tap(160, 240, hold=0.04, after=0.12)
    d.tap(160, 240, hold=0.04, after=0.12)
    time.sleep(0.8)
    d.hold("main", 1.0)
    menu = d.capture("ctl-menu", settle=0.6)
    if same(still(menu, None), still(home, None), set(range(8))):
        bad.append("Main held did not open the power menu")
    close_menu()
    if not same(still(d.capture("ctl-menu-closed", settle=0.6), None), still(home, None), set(range(8))):
        bad.append("the power menu did not close with Cancel")
    count = lambda: int(d.ssh("ls /var/lib/blackbird/Pictures/Screenshots 2>/dev/null | wc -l; ls ~blackbird/Pictures/Screenshots 2>/dev/null | wc -l").split()[-1])
    shots = count()
    combo(0.2)
    if count() != shots + 1:
        bad.append(f"Main + Volume − short saved {count() - shots} screenshots, not 1")
    combo(2.5)
    if same(still(d.capture("ctl-combo-menu", settle=0.6), None), still(home, None), set(range(8))):
        bad.append("Main + Volume − held did not open the power menu")
    close_menu()
    return bad


def volume_buttons(d):
    """ctl-vol-long, ctl-vol-double, ctl-vol-taps, ctl-vol-double-focus: while sound plays, a
    press is one volume step at once; held, the volume keeps stepping (as the focus does in
    navigation); a double press takes its first step back and changes the track (T1-062, T1-063
    as amended 2026-10-26). Presses apart are steps each; a third quick press is a step again.
    With nothing playing, a double press is two focus steps."""
    def log(since):
        out = d.ssh(f"journalctl -t composer --since @{since} --no-pager -o cat")
        return {k: out.count(k) for k in ("volume step\n", "volume step, held", "volume step undone", "track, double press")}

    def now():
        return d.ssh("date +%s.%N").strip()

    bad = []
    d.open_screen("Controls")
    d.press("volume-down")
    ring = d.ring("vol-0")
    d.ssh("(speaker-test -c 2 -t sine -f 440 -l 0 >/dev/null 2>&1 &); sleep 1")
    try:
        cases = [
            ("held 1.5 s", lambda: d.hold("volume-down", 1.5),
             lambda c: c["volume step\n"] == 1 and c["volume step, held"] >= 3 and c["track, double press"] == 0),
            ("double", lambda: d.press("volume-up", 2, gap=0.12),
             lambda c: c["volume step\n"] == 1 and c["volume step undone"] == 1 and c["track, double press"] == 1),
            ("triple", lambda: d.press("volume-up", 3, gap=0.12),
             lambda c: c["volume step\n"] == 2 and c["volume step undone"] == 1 and c["track, double press"] == 1),
            ("two apart", lambda: d.press("volume-down", 2, gap=0.6),
             lambda c: c["volume step\n"] == 2 and c["track, double press"] == 0),
        ]
        for name, act, ok in cases:
            t = now()
            act()
            time.sleep(0.8)
            c = log(t)
            if not ok(c):
                bad.append(f"sound playing, {name}: {c}")
        if d.ring("vol-1") != ring:
            bad.append("the focus moved while the buttons were the volume")
    finally:
        d.ssh("pkill speaker-test; true")
    time.sleep(1)
    t = now()
    d.press("volume-down", 2, gap=0.12)
    time.sleep(0.6)
    c = log(t)
    moved = d.ring("vol-2")
    if c["track, double press"] or c["volume step\n"]:
        bad.append(f"nothing playing, a double press acted on the volume: {c}")
    if moved == ring:
        bad.append("nothing playing, a double press did not move the focus")
    return bad


def repeat(d):
    """ctl-repeat: Volume held keeps moving the focus (the composer's repeat), and stops on release:
    the screen changes between two moments of the hold, and not after it."""
    import threading
    d.open_screen("Virtual")
    d.press("volume-down")
    held = threading.Thread(target=d.hold, args=("volume-down", 2.5))
    held.start()
    time.sleep(1.0)
    a = d.capture("repeat-a", settle=0)
    time.sleep(0.8)
    b = d.capture("repeat-b", settle=0)
    held.join()
    c = d.capture("repeat-c", settle=0.5)
    e = d.capture("repeat-d", settle=0.8)
    bad = []
    if same(still(a, None), still(b, None), set(range(8))):
        bad.append("held, the focus did not keep moving")
    if not same(still(c, None), still(e, None), set(range(8))):
        bad.append("released, it kept moving")
    return bad


def repeat_direction(d):
    """ctl-repeat-direction: held, each volume button keeps moving the focus its own way and stops
    at its end (T1 controls spec §1.3, input events §3.7), in the UI primitives activity's list:
    Volume + held past the first line stays there, Volume − held runs to the last line and stays,
    and Volume + held from there moves up; an attached keyboard's Shift+Tab held stays at the
    first line too. Which line has the focus is told by what the ring holds (where the view
    scrolls the first line depends on where it was before)."""
    d.keyboard("esc")
    d.keyboard("esc")
    time.sleep(0.5)
    d.press("volume-up")  # shows the focus, on the list's first line
    first = d.focused("dir-first")
    if first is None:
        return ["the focus did not show on the list"]
    bad = []
    d.press("volume-down", 4)
    d.hold("volume-up", 5.0)
    if not png.same(d.focused("dir-top", settle=0.6), first):
        bad.append("Volume + held past the first line did not stay there (dir-top)")
    d.hold("volume-down", 8.0)
    last = d.focused("dir-last", settle=0.6)
    d.hold("volume-down", 2.0)
    if last is None or not png.same(d.focused("dir-last-still", settle=0.6), last):
        bad.append("Volume − held past the last line did not stay there (dir-last-still)")
    d.hold("volume-up", 1.0)
    up = d.focused("dir-up", settle=0.6)
    if up is None or png.same(up, last):
        bad.append("Volume + held from the last line did not move up (dir-up)")
    # An attached keyboard's Shift+Tab, held past the first line, stays there too: the screen's
    # end stop puts Shift back down after its Tab (Blackbird UI FocusNav.shift).
    d.hold("volume-up", 5.0)
    d.press("volume-down", 4)
    d.q.key("shift", True)
    d.hold_key("tab", 5.0)
    d.q.key("shift", False)
    if not png.same(d.focused("dir-kb-top", settle=0.6), first):
        bad.append("Shift+Tab held past the first line did not stay there (dir-kb-top)")
    return bad


def hang_input(d):
    """ctl-hang-input: keys pressed while the activity hangs are dropped, not queued: when it
    comes back, nothing acts by surprise and the focus is where it was."""
    d.open_screen("Exceptions")
    d.press("volume-down")  # from Panic to "Hang for 5 s"
    on_hang = d.ring("hang-before")
    d.press("action")  # the activity sleeps 5 s
    time.sleep(1.0)  # past the composer's ping and its 500 ms
    d.press("volume-down", times=3, gap=0.3)
    time.sleep(5.5)
    after = d.ring("hang-after", settle=0.5)
    return [] if after == on_hang else [f"keys during the hang acted: the focus went from {on_hang} to {after}"]
