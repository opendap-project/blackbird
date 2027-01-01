"""t1_record: the virtual T1's board layer against the T1 controls and status LED record (RFC 0024).

The board layer (layers/boards/virtual-t1-board.toml) carries the T1's `presses` and `status_led` in the device
description's form (device/docs/specs/hardware-support.md §3). Their source is t1's record
`records/controls-and-status-led.toml` (opendap.controls-and-status-led/v1), read from t1's product export at the
tag emulator/component.toml pins, found with `odw component export t1 product`:

    PYTHONPATH=emulator/runner/src python3 -m blackbird_emulator.t1_record --check [--export DIR]

Exit status: 0 the layer states the record, 1 it differs, 2 the export cannot be read.
"""
import json
import pathlib
import subprocess
import sys
import tomllib

EMULATOR = pathlib.Path(__file__).resolve().parents[3]
LAYER = EMULATOR / "layers" / "boards" / "virtual-t1-board.toml"
RECORD = "records/controls-and-status-led.toml"
SCHEMA = "opendap.controls-and-status-led/v1"
SECTIONS = ("presses", "status_led")
FAMILIES = {"Red", "Amber", "Green", "Blue", "White"}


def description_form(record):
    """{presses, status_led}: the record's values as the device description states them."""
    if record.get("schema") != SCHEMA:
        raise ValueError(f"the record is {record.get('schema')!r}, this check reads {SCHEMA}")
    press = {p["id"]: p.get("threshold_ms") for p in record["press"]}
    patterns = [{"id": p["id"], **{k: p[k] for k in ("period_ms", "on_ms") if k in p}} for p in record["pattern"]]
    states = []
    for s in record["state"]:
        if "priority" not in s:  # normal operation: the LED is dark, no state
            continue
        state = {"id": s["id"], "priority": s["priority"]}
        if s.get("colour") in FAMILIES:
            state |= {"color": s["colour"].lower(), "pattern": s["pattern_id"]}
        if "every_ms" in s:
            state["every_ms"] = s["every_ms"]
        states.append(state)
    return {
        "presses": {"long_ms": press["long"], "hold_ms": press["hold"], "double_ms": record["double_press_ms"]},
        "status_led": {
            "battery_low_percent": record["battery_low_percent"],
            "battery_critical_percent": record["battery_critical_percent"],
            "protected_priority": record["protected_priority"],
            "patterns": patterns,
            "states": states,
        },
    }


def _by_id(items):
    return {i["id"]: i for i in items}


def errors(layer, record):
    """Each way the layer's sections differ from the record, as a sentence."""
    want, out = description_form(record), []
    for section in SECTIONS:
        if section not in layer:
            out.append(f"{section}: missing")
            continue
        have, need = layer[section], want[section]
        for key in need:
            if isinstance(need[key], list):
                h, n = _by_id(have.get(key, [])), _by_id(need[key])
                for i in sorted(n.keys() - h.keys()):
                    out.append(f"{section}.{key}: {i} missing (the record has it)")
                for i in sorted(h.keys() - n.keys()):
                    out.append(f"{section}.{key}: {i} is not in the record")
                for i in sorted(n.keys() & h.keys()):
                    if h[i] != n[i]:
                        out.append(f"{section}.{key}: {i} is {h[i]}, the record says {n[i]}")
            elif have.get(key) != need[key]:
                out.append(f"{section}.{key}: {have.get(key)}, the record says {need[key]}")
        for key in sorted(have.keys() - need.keys()):
            out.append(f"{section}.{key}: not in the record")
    return out


def export_dir():
    """t1's product export at the pinned tag (odw component export)."""
    r = subprocess.run(["odw", "component", "export", "--json", "t1", "product", "--consumer", str(EMULATOR)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr)
        return None
    return pathlib.Path(json.loads(r.stdout)["path"])


def main(argv):
    if not argv or argv[0] != "--check" or len(argv) not in (1, 3) or (len(argv) == 3 and argv[1] != "--export"):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    folder = pathlib.Path(argv[2]) if len(argv) == 3 else export_dir()
    if folder is None or not (folder / RECORD).is_file():
        print(f"t1_record: no {RECORD} in t1's product export", file=sys.stderr)
        return 2
    errs = errors(tomllib.loads(LAYER.read_text()), tomllib.loads((folder / RECORD).read_text()))
    for e in errs:
        print(f"{LAYER.relative_to(EMULATOR.parent)}: {e}", file=sys.stderr)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
