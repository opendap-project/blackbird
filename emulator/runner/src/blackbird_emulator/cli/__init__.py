"""opendap emulator: run and drive virtual OpenDAP devices.

Every command acts on one model (--model, or OPENDAP_EMULATOR_MODEL; default virtual-t1). Output is text for
people; every command takes --json and prints its result as a JSON document instead (its own schema
where it has one, else blackbird.emulator-result/v1). Exit status: 0 success, 1 the operation
failed, 2 a usage or data error.

One module per domain: model (models, describe, frame, qemu-args), lifecycle (start, window, stop,
reboot, status, ssh, console), ui, input, media (screen, usb, sd) and power (hw, power, light, led).
"""
import argparse
import json
import os
import sys

from .. import compose, paths
from ..instance import Instance, InstanceError
from ..qmp import QmpError
from . import input as input_, lifecycle, media, model, power, ui
from .common import json_flag

DOMAINS = (model, lifecycle, ui, input_, media, power)
# The summary its tools.toml entry gives (blackbird/tools.toml), first in --help (command standard §6).
SUMMARY = "Run and drive virtual OpenDAP devices"
EXAMPLES = """examples:
  opendap emulator start --window --wait
  opendap emulator status --json
  opendap emulator input press volume-up"""


class _Parser(argparse.ArgumentParser):
    def format_help(self):
        return f"{self.prog}: {SUMMARY}\n\n{super().format_help()}"


def parser():
    p = _Parser(prog="opendap emulator", description=f"{SUMMARY}.", epilog=EXAMPLES,
                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", default=os.environ.get("OPENDAP_EMULATOR_MODEL", "virtual-t1"), help="model to act on (default: virtual-t1)")
    p.add_argument("--dry-run", action="store_true",
                   help="say what a command that changes the device or its files would do, and do nothing")
    sub = p.add_subparsers(dest="command", required=True, metavar="COMMAND", parser_class=argparse.ArgumentParser)
    common = json_flag()
    for domain in DOMAINS:
        domain.add(sub, common)
    return p


def run(args):
    """Runs the command; prints its text, or its document under --json; its exit status."""
    inst = None if args.handler.__module__ == model.__name__ else Instance(args.model)
    out = args.handler(args, inst)
    if args.json:
        if out.doc is not None:
            print(json.dumps(out.doc))
    elif out.text is not None:
        print(out.text)
    return out.status


# The value each command sets, when it is given one: without it, the command only reads.
SETTERS = {("power", "battery"): "level", ("power", "charger"): "state", ("ui", "debug"): "state",
           ("ui", "activity"): "name", ("light", None): "lux"}
# Commands that only read, whatever their arguments.
READS = {"models", "describe", "frame", "qemu-args", "status", "hw", "led", "console", ("usb", "list")}


def changes(args):
    """Whether the command changes the device, the instance or a file (command standard §5: --dry-run)."""
    c, action = args.command, getattr(args, "action", None)
    if c in READS or (c, action) in READS or (c == "reboot" and args.list):
        return False
    setter = SETTERS.get((c, action))
    return getattr(args, setter) is not None if setter else True


# Each failure's stable code, hint and fix (command standard §5), and its exit status.
ERRORS = (
    (ValueError, "input.invalid", 2, "a value is out of range or malformed", "opendap emulator {command} --help"),
    (compose.CompositionError, "model.invalid", 2, "the model's description does not compose", "opendap emulator models"),
    (paths.NotFound, "workspace.not_found", 2, "a folder of the blackbird checkout that holds the emulator is missing",
     "git clone https://github.com/opendap-project/blackbird"),
    (InstanceError, "device.unavailable", 1, "the virtual device is not in the state this command needs",
     "opendap emulator status"),
    (QmpError, "device.qmp", 1, "QEMU refused the request; the device may be stopping or busy", "opendap emulator status"),
    (OSError, "io.failed", 1, "a file or a program the command needs failed", "opendap emulator status"),
)


def report(e, args):
    """The error as text on stderr, and as an opendap.error/v1 document on stdout under --json."""
    for kind, code, status, hint, fix in ERRORS:
        if isinstance(e, kind):
            break
    fix = fix.format(command=args.command)
    print(f"opendap emulator: error {code}: {e}\n  hint: {hint}\n  fix: {fix}", file=sys.stderr)
    if getattr(args, "json", False):
        print(json.dumps({"schema": "opendap.error/v1", "ok": False,
                          "error": {"code": code, "message": str(e), "hint": hint, "fix": [{"command": fix}]}}))
    return status


def main(argv=None):
    args = parser().parse_args(argv)
    if args.dry_run and changes(args):
        words = [a for a in (argv if argv is not None else sys.argv[1:]) if a != "--dry-run"]
        print(f"opendap emulator: --dry-run: nothing changed; it would run: opendap emulator {' '.join(words)}", file=sys.stderr)
        return 0
    try:
        return run(args)
    except tuple(kind for kind, *_ in ERRORS) as e:
        return report(e, args)
