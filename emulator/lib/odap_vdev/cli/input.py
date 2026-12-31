"""Input: the controls by role, a keyboard on the device, and touch on the display."""
import pathlib
import time
import tomllib

from .. import compose
from ..qmp import QmpError
from .common import Out, in_display, qmp, result

# Touch timing: a tap's hold, a swipe's duration and its steps, the same as inject's on the device.
GESTURES = tomllib.loads((pathlib.Path(__file__).resolve().parents[4] / "testing/inject/gestures.toml").read_text())
TAP_HOLD_MS = GESTURES["tap_hold_ms"]
SWIPE_MS = GESTURES["swipe_ms"]
SWIPE_STEPS = GESTURES["swipe_steps"]

# QEMU's key code for a Linux key name: the same word, except where QEMU names it otherwise.
QEMU_KEY_NAMES = {"enter": "ret", "escape": "esc", "space": "spc", "leftshift": "shift",
                  "leftctrl": "ctrl", "leftalt": "alt"}


def qcode(controls, role):
    """The QEMU key that presses the control of `role`."""
    found = [k["qcode"] for k in controls if k["role"] == role and k.get("qcode")]
    if not found:
        roles = sorted({k["role"] for k in controls})
        raise ValueError(f"no control with role {role!r} (roles: {', '.join(roles)})")
    return found[0]


def keyboard(args, inst):
    qmp(inst).key(QEMU_KEY_NAMES.get(args.key, args.key), args.state == "down")
    return Out(f"keyboard {args.key} {args.state}", result("input keyboard", key=args.key, state=args.state))


def key(args, inst):
    q = qmp(inst)
    q.key(qcode(compose.controls(inst.model), args.role), args.state == "down")
    return Out(f"{args.role} {args.state}", result("input key", role=args.role, state=args.state))


def press(args, inst):
    q = qmp(inst)
    controls = compose.controls(inst.model)
    keys = [qcode(controls, role) for role in args.roles]
    roles = " + ".join(args.roles)
    # Held past the PMIC's time, `main` cuts the power, as the board's PMIC does in hardware:
    # no orderly shutdown, like pulling the battery.
    cut = compose.forced_power_off_ms(inst.model) if "main" in args.roles else None
    for k in keys:
        q.key(k, True)
    if cut is not None and args.hold >= cut:
        time.sleep(cut / 1000)
        q.cmd("quit")
        return Out(f"held {roles} {cut} ms: the PMIC cut the power",
                   result("input press", roles=args.roles, hold_ms=cut, power_cut=True))
    time.sleep(args.hold / 1000)
    try:
        for k in keys:
            q.key(k, False)
    except QmpError:
        pass  # the instance powered off while the controls were held
    return Out(f"pressed {roles} for {args.hold} ms",
               result("input press", roles=args.roles, hold_ms=args.hold, power_cut=False))


def tap(args, inst):
    q = qmp(inst)
    w, h = in_display(inst, (args.x, args.y))
    q.pointer(args.x, args.y, w, h)
    q.pointer(args.x, args.y, w, h, True)
    time.sleep(args.hold / 1000)
    q.pointer(args.x, args.y, w, h, False)
    return Out(f"tapped {args.x},{args.y}", result("input tap", point=[args.x, args.y], hold_ms=args.hold))


def swipe(args, inst):
    q = qmp(inst)
    w, h = in_display(inst, (args.x1, args.y1), (args.x2, args.y2))
    q.pointer(args.x1, args.y1, w, h)
    q.pointer(args.x1, args.y1, w, h, True)
    for i in range(1, SWIPE_STEPS + 1):
        time.sleep(args.duration / 1000 / SWIPE_STEPS)
        q.pointer(args.x1 + (args.x2 - args.x1) * i // SWIPE_STEPS, args.y1 + (args.y2 - args.y1) * i // SWIPE_STEPS, w, h)
    q.pointer(args.x2, args.y2, w, h, False)
    return Out(f"swiped {args.x1},{args.y1} to {args.x2},{args.y2}",
               result("input swipe", start=[args.x1, args.y1], end=[args.x2, args.y2], duration_ms=args.duration))


def add(sub, common):
    inp = sub.add_parser("input", help="controls and touch").add_subparsers(dest="action", required=True, metavar="ACTION")
    s = inp.add_parser("press", parents=[common], help="press a control by its role, or several at once (a combination)")
    s.add_argument("roles", nargs="+", metavar="role",
                   help="roles of the model's controls: action, volume-up, volume-down, main…; "
                        "several are pressed together, in order, and released together")
    s.add_argument("--hold", type=int, default=100, metavar="MS",
                   help="how long; main held as long as the board's PMIC time cuts the power")
    s.set_defaults(handler=press)
    s = inp.add_parser("key", parents=[common], help="press or release a control by its role, as a finger does")
    s.add_argument("role")
    s.add_argument("state", choices=["down", "up"])
    s.set_defaults(handler=key)
    s = inp.add_parser("keyboard", parents=[common],
                       help="a key of a keyboard attached to the device, by its Linux name (left, enter…): not a control")
    s.add_argument("key")
    s.add_argument("state", choices=["down", "up"])
    s.set_defaults(handler=keyboard)
    s = inp.add_parser("tap", parents=[common], help="touch a display pixel")
    s.add_argument("x", type=int)
    s.add_argument("y", type=int)
    s.add_argument("--hold", type=int, default=TAP_HOLD_MS, metavar="MS")
    s.set_defaults(handler=tap)
    s = inp.add_parser("swipe", parents=[common], help="drag from one pixel to another")
    for a in ("x1", "y1", "x2", "y2"):
        s.add_argument(a, type=int)
    s.add_argument("--duration", type=int, default=SWIPE_MS, metavar="MS")
    s.set_defaults(handler=swipe)
