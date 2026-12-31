# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Scenarios of the system layers: the status bar, the host's exceptions, the composer's restart."""

import time

import png
from .common import BLACK, same, still, tinted


def status_bar_owner(d):
    """gest-bar-owner: a contact that starts in the status bar is the system's: the list under it
    does not move, and the ring stays where it was."""
    d.open_screen("Virtual")
    d.press("volume-down")
    before = d.capture("bar-0", settle=0.6)
    ring = png.bounds(before, (255, 135, 77), (14, 22, 26))
    d.swipe(160, 8, 160, 300, ms=300)
    after = d.capture("bar-1", settle=0.8)
    bad = []
    if not same(still(after, None, [(160, 300)]), still(before, None, [(160, 300)]), set(range(4))):
        bad.append("the list moved under a swipe from the status bar")
    if png.bounds(after, (255, 135, 77), (14, 22, 26)) != ring:
        bad.append("the activity's ring changed")
    return bad


# The battery's icon in the status bar: its 16 px box at the bar's right end (composer spec §2:
# 16 px side margins, the icon 16 px, centred on the 28 px bar).
BATTERY_BOX = (288, 6, 304, 22)


POWER = "/sys/module/test_power/parameters"


def battery_icon(d, name, percent, charging):
    """The battery set to `percent`, charging or not (the virtual board's test_power), and the
    pixels of its icon then."""
    state = "charging" if charging else "discharging"
    ac = "on" if charging else "off"
    d.ssh(f"echo {ac} > {POWER}/ac_online; echo {state} > {POWER}/battery_status; "
          f"echo {percent} > {POWER}/battery_capacity")
    img = d.capture(name, settle=1.5)
    x0, y0, x1, y1 = BATTERY_BOX
    c = img.channels
    return [tuple(img.rows[y][x * c:x * c + 3]) for y in range(y0, y1) for x in range(x0, x1)]


def status_bar_battery(d):
    """sb-battery: the battery's icon in the status bar shows the nearest of its five levels (13 %
    one bar, 12 % none), amber at 15 % or less while discharging, and, while charging, the battery
    with its bolt inside whatever the level, never amber (SYS-038, SYS-076). The battery is put
    back as it was."""
    import tokens
    amber, plain = tokens.colour("state-warning"), tokens.colour("text-secondary")
    # test_power reads its battery_status parameter back as "on": the state comes from the class.
    supply = "/sys/class/power_supply"
    was = d.ssh(f"cat {supply}/test_battery/capacity {supply}/test_battery/status {supply}/test_ac/online").split()
    bad = []
    try:
        half = battery_icon(d, "sb-50", 50, False)
        one = battery_icon(d, "sb-13", 13, False)
        none = battery_icon(d, "sb-12", 12, False)
        charging = [battery_icon(d, f"sb-charging-{p}", p, True) for p in (10, 50, 100)]
        if one == none:
            bad.append("13 % and 12 % look the same (one bar against none)")
        if not tinted(half, plain) or tinted(half, amber):
            bad.append("50 % discharging is not in the secondary text colour")
        if not (tinted(one, amber) and tinted(none, amber)):
            bad.append("13 % and 12 % discharging are not amber")
        if not all(c == charging[0] for c in charging):
            bad.append("charging does not show the same glyph at 10, 50 and 100 %")
        if charging[0] in (half, one, none):
            bad.append("charging looks like a level glyph")
        if any(tinted(c, amber) for c in charging):
            bad.append("charging at 10 % is amber")
    finally:
        if len(was) == 3:
            capacity, status, ac = was
            ac = "on" if ac == "1" else "off"
            d.ssh(f"echo {ac} > {POWER}/ac_online; echo {status.lower()} > {POWER}/battery_status; "
                  f"echo {capacity} > {POWER}/battery_capacity")
    return bad


def exceptions(d):
    """life-exceptions: when the activity panics or exits, the composer starts it again, back on its
    list."""
    bad = []
    d.keyboard("esc")
    d.keyboard("esc")
    home_img = d.capture("exc-home", settle=0.8)
    # A restarted activity opens with the ring hidden: where it was is not compared.
    ring = png.bounds(home_img, (255, 135, 77), (14, 22, 26))
    home = still(home_img, ring, [(290, 95)])
    for name, presses in (("panic", 0), ("exit", 2)):
        d.open_screen("Exceptions")
        d.press("volume-down", presses)  # Panic first, Exit two below it
        d.press("action")
        time.sleep(5)
        back = still(d.capture(f"exc-{name}", settle=0.8), ring, [(290, 95)])
        if not same(back, home, set(range(4))):
            bad.append(f"after {name}, the activity is not back on its list")
    return bad


def composer_restart(d):
    """life-restart: the composer restarted, the activity is back on screen."""
    d.ssh("systemctl restart blackbird-composer")
    time.sleep(4)
    img = d.capture("restart")
    lit = 1 - png.share(img, BLACK, (8, 8, 8))
    return [] if lit > 0.2 else [f"after a restart only {lit:.0%} of the display is lit"]
