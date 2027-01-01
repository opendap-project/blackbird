"""The device's interface options for development: the debug UI mode and the activity the composer
starts in place of the product."""
import re

from .common import Out, remember, result

# A drop-in, so the activity survives a reboot (the /run flag lasts one boot).
DROPIN = "/etc/systemd/system/blackbird-composer.service.d/activity.conf"


def activity(args, inst):
    if args.name == "off":
        inst.ssh(f"rm -f {DROPIN} /run/blackbird/composer/activity && systemctl daemon-reload && systemctl restart blackbird-composer")
    elif args.name:
        if not re.fullmatch(r"[a-z0-9-]+", args.name):
            raise ValueError(f"not an activity name: {args.name}")
        inst.ssh(f"mkdir -p {DROPIN.rsplit('/', 1)[0]} && printf '[Service]\\nEnvironment=BLACKBIRD_ACTIVITY={args.name}\\n' > {DROPIN}"
                 " && systemctl daemon-reload && systemctl restart blackbird-composer")
    r = inst.ssh("systemctl show -p Environment blackbird-composer | grep -o 'BLACKBIRD_ACTIVITY=[^ ]*' | cut -d= -f2; "
                 "cat /run/blackbird/composer/activity 2>/dev/null", check=False)
    name = r.stdout.split()[0] if r.stdout.split() else None
    return Out(name or "off (the product)", result("ui activity", activity=name))


def debug(args, inst):
    if args.state:
        # The switch file overrides the board's default; the composer and the activity watch it and
        # switch in place: nothing restarts, so the mode looks at whatever state is on screen.
        v = 1 if args.state == "on" else 0
        inst.ssh(f"echo {v} > /run/blackbird/debug/ui && {remember('debug-ui', v)}")
    r = inst.ssh("cat /run/blackbird/debug/ui 2>/dev/null || (systemctl show -p Environment blackbird-composer | "
                 "grep -q 'BLACKBIRD_DEBUG_UI=1' && echo 1 || echo 0)", check=False)
    on = r.stdout.strip() == "1"
    return Out("on" if on else "off", result("ui debug", debug_ui=on))


def add(sub, common):
    ui = sub.add_parser("ui", help="the device's interface options for development").add_subparsers(
        dest="action", required=True, metavar="ACTION")
    s = ui.add_parser("debug", parents=[common],
                      help="the debug UI mode (blueprint), or turn it on or off, in place: nothing restarts")
    s.add_argument("state", nargs="?", choices=["on", "off"])
    s.set_defaults(handler=debug)
    s = ui.add_parser("activity", parents=[common],
                      help="the activity the composer starts in place of the product, kept across reboots, "
                           "or 'off' (the composer restarts)")
    s.add_argument("name", nargs="?", help="for example ui-primitives, or off")
    s.set_defaults(handler=activity)
