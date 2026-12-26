# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Blackbird's own folders the scenarios need (emulator/, ui/: the checkout that holds them, else
ODAP_BLACKBIRD_DIR; no workspace list, BP-22), and the design tokens the scenarios look for on the display,
read from Blackbird UI's published tokens (export/css/tokens.css) as the composer reads them: never typed by
hand."""

import os
import re
import sys
from pathlib import Path


def folder(name, start=None):
    """The `name` folder of blackbird (emulator, ui): in the checkout that holds `start` (default: this
    file), else under ODAP_BLACKBIRD_DIR; else exit with how to provide it."""
    start = Path(start or Path(__file__).resolve().parent)
    top = next((d for d in (start, *start.parents) if (d / ".git").exists()), None)
    base = os.environ.get("ODAP_BLACKBIRD_DIR")
    for cand in (top and top / name, base and Path(base) / name):
        if cand and cand.is_dir():
            return cand
    sys.exit(f"e2e: no {name}/ folder of blackbird (run from a blackbird checkout, or set ODAP_BLACKBIRD_DIR)")


def colour(name, css=None):
    """The token `--<name>` as an (r, g, b) tuple of 8-bit sRGB."""
    css = css or folder("ui") / "export" / "css" / "tokens.css"
    m = re.search(rf"^\s*--{re.escape(name)}:\s*#([0-9A-Fa-f]{{6}});", css.read_text(), re.M)
    if not m:
        raise KeyError(f"{css} has no colour --{name}")
    return tuple(int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4))
