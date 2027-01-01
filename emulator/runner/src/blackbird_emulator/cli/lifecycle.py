"""The device's life: start, the window, stop, reboot, status, and the shell and console."""
import argparse
import os
import subprocess

from ..instance import InstanceError
from .common import Out, result, running


def start(args, inst):
    lan = inst.start(window=args.window, on_top=args.on_top, framed=args.frame)
    if lan:
        net = lan
    elif os.environ.get("OPENDAP_EMULATOR_NET") == "user":
        net = "off (OPENDAP_EMULATOR_NET=user; management link only)"
    else:
        net = "none (management link only; odw vmnet install)"
    text = f"{inst.name} started; LAN: {net}"
    if args.wait and not inst.wait_ssh():
        if not args.json:
            print(text)
        raise InstanceError("the management link did not answer")
    return Out(text, result("start", name=inst.name, lan=lan, net=net))


def window(args, inst):
    running(inst)
    inst.open_window(on_top=args.on_top, framed=args.frame)
    return Out("window opened", result("window", opened=True))


def stop(args, inst):
    inst.stop()
    return Out("stopped", result("stop", state="stopped"))


def reboot(args, inst):
    if args.list:
        modes = inst.boot_modes()
        return Out("\n".join(modes), result("reboot", modes=modes))
    inst.reboot(args.mode)
    text = "rebooting" + ("" if args.mode == "normal" else f" into the {args.mode} boot mode, once")
    return Out(text, result("reboot", mode=args.mode))


def status(args, inst):
    st = inst.status()
    lines = [f"{st['name']} ({st['model']}): {st['state']}" + (f", pid {st['pid']}" if st["pid"] else "")]
    lines += [f"  {k}: {v}" for k, v in st["endpoints"].items()]
    lines.append(f"  image: {st['image']['path']} ({'present' if st['image']['present'] else 'missing'})")
    return Out("\n".join(lines), st)


def ssh(args, inst):
    argv = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
    if not args.json:
        os.execvp("ssh", inst.ssh_argv(argv))
    r = subprocess.run(inst.ssh_argv(argv), capture_output=True, text=True)
    doc = result("ssh", returncode=r.returncode, stdout=r.stdout, stderr=r.stderr)
    return Out(doc=doc, status=0 if r.returncode == 0 else 1)


def console(args, inst):
    if args.json:
        raise ValueError("console follows the serial log as it grows and has no JSON form; "
                         "status --json names the file (console_log)")
    os.execvp("tail", ["tail", "-f", str(inst.console_log)])


def add(sub, common):
    s = sub.add_parser("start", parents=[common], help="boot the model in the background")
    s.add_argument("--window", action="store_true", help="also show its display in a window, at the panel's pixels")
    s.add_argument("--on-top", action=argparse.BooleanOptionalAction, default=True,
                   help="keep the window above other windows (default; --no-on-top to turn it off)")
    s.add_argument("--frame", action=argparse.BooleanOptionalAction, default=True,
                   help="draw the device around its display, with the sidebar of hardware actions (default)")
    s.add_argument("--wait", action="store_true", help="return once the management link answers")
    s.set_defaults(handler=start)
    s = sub.add_parser("window", parents=[common], help="open the simulator window of the running device")
    s.add_argument("--on-top", action=argparse.BooleanOptionalAction, default=True)
    s.add_argument("--frame", action=argparse.BooleanOptionalAction, default=True)
    s.set_defaults(handler=window)
    sub.add_parser("stop", parents=[common], help="orderly power-off").set_defaults(handler=stop)
    s = sub.add_parser("reboot", parents=[common], help="reboot, optionally into another boot mode")
    s.add_argument("--mode", default="normal", help="normal, debug, or a mode of the board (reboot --list)")
    s.add_argument("--debug", action="store_const", const="debug", dest="mode", help="the same as --mode debug")
    s.add_argument("--list", action="store_true", help="the boot modes the device has")
    s.set_defaults(handler=reboot)
    sub.add_parser("status", parents=[common], help="state and endpoints").set_defaults(handler=status)
    s = sub.add_parser("ssh", parents=[common],
                       help="a shell, or a command, on the device (--json: run it and print its output)")
    s.add_argument("argv", nargs=argparse.REMAINDER)
    s.set_defaults(handler=ssh)
    sub.add_parser("console", parents=[common], help="follow the serial console").set_defaults(handler=console)
