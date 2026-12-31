# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""The end-to-end scenarios (ADR 0014, level L3): each drives the virtual T1 as a person would and
checks what the display shows, saving its captures as evidence. Each names the matrix cases it
covers (docs/verification/primitives-matrix.toml). A scenario returns the list of what failed.

One module per family (common helpers, navigation, display, controls, system); ALL is the run order."""

from .controls import hang_input, repeat, repeat_direction, system_controls, volume_buttons
from .display import blueprint, display_off_focus, display_wake, layers_touch, reduce_motion, scrim_variants
from .navigation import first_touch, hidden_first_key, keyboard, nav_ends, nav_entry, turns
from .system import composer_restart, exceptions, status_bar_battery, status_bar_owner

# The scenarios in the order they run (cheap and harmless first, the restart last), with the matrix
# cases each covers.
ALL = [
    ("nav_entry", nav_entry, ["nav-entry-20"]),
    ("hidden_first_key", hidden_first_key, ["nav-hidden-action"]),
    ("first_touch", first_touch, ["nav-touch-first", "nested-scroll", "tr-pager-touch", "virt-shelf"]),
    ("keyboard", keyboard, ["kb-layout", "kb-dismiss", "nav-fields-hidden"]),
    ("nav_ends", nav_ends, ["nav-ends", "nav-ends-fast"]),
    ("blueprint", blueprint, ["vis-noblueprint", "life-blueprint"]),
    ("display_wake", display_wake, ["disp-wake"]),
    ("system_controls", system_controls, ["ctl-main"]),
    ("volume_buttons", volume_buttons, ["ctl-vol-long", "ctl-vol-double", "ctl-vol-taps", "ctl-vol-double-focus"]),
    ("scrim_variants", scrim_variants, ["blur-reduce-tr", "blur-blueprint"]),
    ("display_off_focus", display_off_focus, ["sem-display-off", "nav-stop-display-off", "nav-modal-display-off"]),
    ("hang_input", hang_input, ["ctl-hang-input"]),
    ("layers_touch", layers_touch, ["nav-popover-touch", "blur-backdrop"]),
    ("repeat", repeat, ["ctl-repeat"]),
    ("repeat_direction", repeat_direction, ["ctl-repeat-direction"]),
    ("turns", turns, ["turns-dial"]),
    ("status_bar_owner", status_bar_owner, ["gest-bar-owner"]),
    ("status_bar_battery", status_bar_battery, ["sb-battery"]),
    ("reduce_motion", reduce_motion, ["tr-reduce", "kb-reduce", "comp-media-reduce"]),
    ("exceptions", exceptions, ["life-exceptions"]),
    ("composer_restart", composer_restart, ["life-restart"]),
]
