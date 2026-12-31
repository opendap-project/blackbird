# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Helpers the scenarios share: boxes, ambient captures, stillness and sharpness, tints."""



BLACK = (0, 0, 0)


def inside(box, size):
    return box is not None and box[0] >= 0 and box[1] >= 0 and box[2] < size[0] and box[3] < size[1]


def ambient(d, name):
    """The rows that change with no key pressed (a loading line, a toast's timer): two captures
    apart, compared. A step that changes no more rows than these changed nothing (they may have
    moved with a scroll, so their count, not their place)."""
    a = d.capture(f"{name}-ambient-a", settle=0.2)
    b = d.capture(f"{name}-ambient-b", settle=0.5)
    return {y for y in range(a.height) if a.rows[y] != b.rows[y]}


def still(img, ring, taps=()):
    """What a key could change on screen, without the status bar (its clock), the focused element
    itself (a text field's caret blinks) and the touch indicator around recent taps (the virtual
    board draws a circle where a finger was): the rest, row by row."""
    boxes = ([ring] if ring else []) + [(x - 26, y - 26, x + 26, y + 26) for x, y in taps]
    c = img.channels
    rows = []
    for y in range(28, img.height):
        row = bytearray(img.rows[y])
        for b in boxes:
            if b[1] <= y <= b[3]:
                x0, x1 = max(0, b[0]), min(img.width - 1, b[2])
                row[x0 * c:(x1 + 1) * c] = bytes((x1 + 1 - x0) * c)
        rows.append(bytes(row))
    return rows, ring


# Screens whose list is too long to walk (100 000 rows): the walk starts from the list's far end,
# reached by the debug jump, and goes on from there as on any screen.
LONG = {"Virtual"}


def same(a, b, moving):
    """Two screens the same but for what moves on its own."""
    return a[1] == b[1] and sum(x != y for x, y in zip(a[0], b[0])) <= len(moving)


def sharpness(img, y0, y1):
    """How much detail a band of the display has: the summed differences between neighbouring
    pixels across it (a frost takes most of it away)."""
    c, total = img.channels, 0
    for y in range(y0, y1):
        row = img.rows[y]
        total += sum(abs(row[i] - row[i + c]) for i in range(0, (img.width - 1) * c, c))
    return total


def tinted(icon, colour):
    """Whether the icon is drawn in `colour`: its brightest pixel, a full stroke's, is that colour
    (the antialiased edges between it and the background are not)."""
    brightest = max(icon, key=sum)
    return sum(abs(a - b) for a, b in zip(brightest, colour)) < 12
