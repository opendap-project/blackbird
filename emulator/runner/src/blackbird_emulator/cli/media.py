"""What goes in and out of the device: the display's picture, USB devices on the USB-C port and the
microSD card."""
import os
import sys
import time

from .. import compose
from ..qmp import QmpError
from .common import Out, qmp, result


def capture(args, inst):
    qmp(inst).cmd("screendump", filename=os.path.abspath(args.file), format="png")
    return Out(args.file, result("screen capture", file=os.path.abspath(args.file)))


def sparse(path, size):
    """A sparse file of `size` bytes, made once: it takes space only as the device writes it."""
    if not path.exists():
        with open(path, "wb") as f:
            f.truncate(size)
    return path


def usb_list(args, inst):
    text = qmp(inst).cmd("human-monitor-command", **{"command-line": "info usb"}).strip()
    return Out(text or "no USB devices", result("usb list", devices=text.splitlines()))


def usb_plug(args, inst):
    q = qmp(inst)
    if args.kind == "storage":
        # The simulator's own stick: sparse, kept in the instance's state.
        image = args.file or str(sparse(inst.state / "usb-disk.img", compose.SD_DEFAULT))
        dev = args.id or "usbdisk"
        q.cmd("blockdev-add", **{"driver": "raw", "node-name": dev, "file": {"driver": "file", "filename": os.path.abspath(image)}})
        q.cmd("device_add", driver="usb-storage", id=dev, drive=dev, bus="xhci.0")
    else:
        dev = args.id or "usbaudio"
        q.cmd("device_add", driver="usb-audio", id=dev, audiodev="usbsnd", bus="xhci.0")
    return Out(f"plugged {dev}", result("usb plug", id=dev, kind=args.kind))


def usb_unplug(args, inst):
    q = qmp(inst)
    q.cmd("device_del", id=args.id)
    time.sleep(0.5)
    try:
        q.cmd("blockdev-del", **{"node-name": args.id})
    except QmpError:
        pass  # not a drive
    return Out(f"unplugged {args.id}", result("usb unplug", id=args.id))


def sd_insert(args, inst):
    q = qmp(inst)
    card = args.file
    if not card:
        # The hardware's card: sparse, so it takes space only as the device writes it.
        size = compose.microsd_card(inst.model)
        path = sparse(inst.state / "microsd.img", size)
        if path.stat().st_size != size:
            # The card holds what the device wrote: it is never recreated to resize it.
            print(f"note: {path} keeps its {path.stat().st_size} bytes; remove it for a {size}-byte card", file=sys.stderr)
        card = str(path)
    q.cmd("blockdev-change-medium", id="sd0", filename=os.path.abspath(card), format="raw")
    return Out(f"microSD inserted: {card}", result("sd insert", card=os.path.abspath(card)))


def sd_eject(args, inst):
    qmp(inst).cmd("eject", id="sd0", force=True)
    return Out("microSD ejected", result("sd eject", card=None))


def add(sub, common):
    screen = sub.add_parser("screen", help="the display").add_subparsers(dest="action", required=True, metavar="ACTION")
    s = screen.add_parser("capture", parents=[common], help="save the display as PNG")
    s.add_argument("file")
    s.set_defaults(handler=capture)

    usb = sub.add_parser("usb", help="USB devices on the USB-C port (host mode)").add_subparsers(
        dest="action", required=True, metavar="ACTION")
    usb.add_parser("list", parents=[common], help="the USB devices plugged in").set_defaults(handler=usb_list)
    s = usb.add_parser("plug", parents=[common], help="plug a device")
    s.add_argument("kind", choices=["storage", "audio"])
    s.add_argument("file", nargs="?", help="raw disk image (storage; default: the simulator's own 1 GiB stick, in the instance's state)")
    s.add_argument("--id")
    s.set_defaults(handler=usb_plug)
    s = usb.add_parser("unplug", parents=[common], help="unplug a device by its id")
    s.add_argument("id")
    s.set_defaults(handler=usb_unplug)

    sd = sub.add_parser("sd", help="the microSD slot").add_subparsers(dest="action", required=True, metavar="ACTION")
    s = sd.add_parser("insert", parents=[common],
                      help="insert a card: FILE, or the hardware's default card ([microsd] card_size, 1 GiB)")
    s.add_argument("file", nargs="?", help="raw image of the card (default: the hardware's own, in the instance's state)")
    s.set_defaults(handler=sd_insert)
    sd.add_parser("eject", parents=[common], help="eject the card").set_defaults(handler=sd_eject)
