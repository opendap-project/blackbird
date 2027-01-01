"""What every command domain shares: its result, the device's settings it keeps, and the checks
on the running device and its display."""
import argparse

from .. import compose
from ..board import SETTINGS_TOOL
from ..instance import InstanceError
from ..qmp import Qmp

# The schema of the document a command prints under --json, when it has no schema of its own.
RESULT = "blackbird.emulator-result/v1"


class Out:
    """A command's result: the text for people and the document for --json (`None`: nothing)."""

    def __init__(self, text=None, doc=None, status=0):
        self.text, self.doc, self.status = text, doc, status


def result(command, **fields):
    """A blackbird.emulator-result/v1 document: the command and what it reports."""
    return {"schema": RESULT, "command": command, **fields}


def json_flag():
    """The parent parser that gives every command --json."""
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--json", action="store_true", help="print the result as a JSON document")
    return p


# The simulator's settings hold across reboots, as a real device keeps its charge and its light: each
# setter also records its value on the device (the board's emulator-settings, restored at boot before
# the composer). An image older than that script just does not remember.
def remember(key, value):
    tool = SETTINGS_TOOL
    return f"{{ ! [ -x {tool} ] || {tool} set {key} {value}; }}"


def running(inst):
    if not inst.pid():
        raise InstanceError(f"{inst.name} is not running (opendap emulator start)")


def qmp(inst):
    running(inst)
    return Qmp(inst.qmp_socket)


def display_of(inst):
    d = compose.display(inst.model)
    if not d:
        raise InstanceError(f"{inst.name} has no display")
    return d["width_px"], d["height_px"]


def in_display(inst, *points):
    w, h = display_of(inst)
    for x, y in points:
        if not (0 <= x < w and 0 <= y < h):
            raise ValueError(f"({x}, {y}) is outside the {w} x {h} display")
    return w, h
