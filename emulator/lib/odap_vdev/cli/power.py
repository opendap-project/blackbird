"""The simulated hardware's physical state and its settings: the battery and the charger (the board's
battery model, test_power), the light on the ambient light sensor and the status LED (the board's
adapter, blackbird-emulator-bsp-hw), and the whole state at once (hw)."""
from .common import Out, remember, result

# The battery model's parameters on the device (the kernel's test_power module).
TEST_POWER = "/sys/module/test_power/parameters"
BATTERY_RANGE = (0, 100)
LIGHT_RANGE = (0, 100000)


def hw(args, inst):
    h = inst.hardware()
    text = (f"microSD: {'in' if h['sd'] else 'out'}; USB: {', '.join(h['usb']) or 'none'}; "
            f"charger: {'on' if h['charger'] else 'off'}; battery: {h['battery'] if h['battery'] is not None else '?'} %; "
            f"LED: {' '.join(map(str, h['led'])) if h['led'] else '?'}; light: {h['light'] if h['light'] is not None else '?'} lx")
    return Out(text, h)


def battery(args, inst):
    if args.level is not None:
        lo, hi = BATTERY_RANGE
        if not lo <= args.level <= hi:
            raise ValueError(f"battery level: {lo} to {hi}")
        inst.ssh(f"echo {args.level} > {TEST_POWER}/battery_capacity && {remember('battery', args.level)}")
    level = inst.ssh("cat", "/sys/class/power_supply/test_battery/capacity").stdout.strip()
    return Out(level + "%", result("power battery", battery=int(level) if level.isdigit() else None))


def charger(args, inst):
    if args.state:
        status = "charging" if args.state == "on" else "discharging"
        inst.ssh(f"echo {args.state} > {TEST_POWER}/usb_online && echo {status} > {TEST_POWER}/battery_status"
                 f" && {remember('charger', args.state)}")
    online = inst.ssh("cat", "/sys/class/power_supply/test_usb/online").stdout.strip() == "1"
    status = inst.ssh("cat", "/sys/class/power_supply/test_battery/status").stdout.strip()
    return Out(f"charger {'on' if online else 'off'}, battery {status.lower()}",
               result("power charger", charger=online, battery_status=status.lower()))


def _adapter(inst):
    # The board's adapter arrives as a development extension, as the system's programs do
    # until packages carry them: say what is missing and how to put it there.
    if inst.ssh("test -x /usr/lib/blackbird/emulator-hw", check=False).returncode != 0:
        raise ValueError("the virtual board's adapter (blackbird-emulator-bsp-hw: status LED, light sensor, "
                         "microphone light) is not on the device: run `opendap deploy --extension board` from the blackbird root")


def light(args, inst):
    # The faceplate's sensor (blackbird-emulator-bsp-hw): the guest's driver reads it as an IIO device.
    _adapter(inst)
    if args.lux is not None:
        lo, hi = LIGHT_RANGE
        if not lo <= args.lux <= hi:
            raise ValueError(f"light: {lo} to {hi} lux")
        inst.ssh(f"echo 'als {args.lux}' > /run/blackbird/emulator/hw && {remember('light', args.lux)}")
    lux = inst.ssh("cat", "/run/blackbird/emulator/als").stdout.strip()
    return Out(lux + " lx", result("light", light=int(lux) if lux.isdigit() else None))


def led(args, inst):
    _adapter(inst)
    rgb = inst.ssh("cat", "/run/blackbird/emulator/led").stdout.strip()
    words = rgb.split()
    value = [int(v) for v in words] if len(words) == 3 and all(v.isdigit() for v in words) else None
    return Out(rgb, result("led", led=value))


def add(sub, common):
    sub.add_parser("hw", parents=[common],
                   help="the virtual hardware's physical state: card, USB, charger, battery").set_defaults(handler=hw)
    power = sub.add_parser("power", help="the simulated battery and charger").add_subparsers(
        dest="action", required=True, metavar="ACTION")
    s = power.add_parser("battery", parents=[common], help="the level in percent, or set it")
    s.add_argument("level", nargs="?", type=int)
    s.set_defaults(handler=battery)
    s = power.add_parser("charger", parents=[common], help="whether a charger is connected, or connect or disconnect it")
    s.add_argument("state", nargs="?", choices=["on", "off"])
    s.set_defaults(handler=charger)
    s = sub.add_parser("light", parents=[common], help="the light on the ambient light sensor in lux, or set it")
    s.add_argument("lux", nargs="?", type=int)
    s.set_defaults(handler=light)
    sub.add_parser("led", parents=[common],
                   help="the colour the status LED shows (r g b, 0-255)").set_defaults(handler=led)
