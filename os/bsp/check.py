#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Board support package conformance (contract.md, blackbird.bsp/v1): a BSP directory against the contract.

  os/bsp/check.py BSP_DIR... [--image os/image]

For each BSP: bsp.toml is a valid manifest; mkosi.conf sets only the settings the contract allows; ExtraTrees
names its own tree and BuildScripts its own scripts; every unit it provides is in the tree, the required ones included; its boot modes and
usr/lib/blackbird/boot-modes.d/ match, each executable; the tree leaves the OS's own files alone. Then the image
definition (--image) names no unit of any BSP outside the contract's units. Prints one line per problem and
exits 1 when there is one.
"""

import argparse
import re
import sys
import textwrap
import tomllib
from pathlib import Path

SCHEMA = "blackbird.bsp/v1"
REQUIRED_UNITS = {"blackbird-device-description.service"}
# The contract's units: the OS may order against these names, and only these, whatever the BSP.
CONTRACT_UNITS = REQUIRED_UNITS
ALLOWED = {
    "Content": {
        "ExtraTrees", "Packages", "RemovePackages", "RemoveFiles", "KernelCommandLine",
        "KernelModulesInclude", "KernelModulesExclude", "KernelModulesInitrdInclude", "KernelModulesInitrdExclude",
        "BuildPackages", "BuildScripts",
    },
    # Only for build scripts that download a pinned, hash-checked source.
    "Build": {"WithNetwork"},
}
# What only the OS writes: its identity, its package sources, its boot modes.
OS_OWNED = ("usr/lib/os-release", "etc/os-release", "etc/apt/", "usr/lib/blackbird/power")
RESERVED_MODES = {"normal", "debug"}
ID = re.compile(r"^cc\.opendap\.[a-z0-9.-]+$")
UNIT = re.compile(r"^blackbird-[a-z0-9-]+\.(service|socket|target|path|timer)$")
MODE = re.compile(r"^[a-z][a-z0-9-]*$")
UNIT_DIR = "usr/lib/systemd/system"
MODES_DIR = "usr/lib/blackbird/boot-modes.d"


def manifest(data):
    """Problems of a parsed bsp.toml (blackbird.bsp/v1)."""
    out = []
    if data.get("schema") != SCHEMA:
        out.append(f"bsp.toml: schema is not {SCHEMA}")
    if set(data) - {"schema", "bsp", "provides"}:
        out.append(f"bsp.toml: unknown keys {sorted(set(data) - {'schema', 'bsp', 'provides'})}")
    bsp, provides = data.get("bsp", {}), data.get("provides", {})
    if set(bsp) != {"id", "name"} or not ID.match(str(bsp.get("id", ""))) or not bsp.get("name"):
        out.append("bsp.toml: [bsp] needs id (cc.opendap.…) and name, nothing else")
    if set(provides) - {"units", "boot_modes"} or "units" not in provides:
        out.append("bsp.toml: [provides] has units and optional boot_modes, nothing else")
    units, modes = provides.get("units", []), provides.get("boot_modes", [])
    for u in units:
        if not UNIT.match(u):
            out.append(f"bsp.toml: unit {u!r} is not blackbird-<name>.<type>")
    for u in sorted(REQUIRED_UNITS - set(units)):
        out.append(f"bsp.toml: does not provide the required unit {u}")
    for m in modes:
        if not MODE.match(m) or m in RESERVED_MODES:
            out.append(f"bsp.toml: boot mode {m!r} is not a free lower-case name")
    if len(set(units)) != len(units) or len(set(modes)) != len(modes):
        out.append("bsp.toml: a unit or boot mode is listed twice")
    return out


def settings(text):
    """Every (section, key, value, line) of a mkosi.conf, each occurrence apart, as mkosi reads them: a section
    may appear more than once and a key may repeat (list settings add up). The file is dedented first; an indented
    line continues only the setting opened since the last section header, joined with a newline; any other
    indented line is reported as not a setting (value None)."""
    out, section, open_setting = [], None, False
    for n, raw in enumerate(textwrap.dedent(text).splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if raw[:1].isspace():
            if open_setting:
                s, k, v, at = out[-1]
                out[-1] = (s, k, f"{v}\n{line}".strip(), at)
            else:
                out.append((section, line, None, n))
            continue
        if line.startswith("[") and line.endswith("]"):
            section, open_setting = line[1:-1].strip(), False
        elif "=" in line:
            key, _, value = line.partition("=")
            out.append((section, key.strip(), value.strip(), n))
            open_setting = True
        else:
            out.append((section, line, None, n))
            open_setting = False
    return out


def entries(value):
    """The entries of a mkosi list setting: separated by commas or whitespace."""
    return [e for e in re.split(r"[,\s]+", value) if e]


def mkosi(text, bsp_dir):
    """Problems of the BSP's mkosi.conf: every occurrence of every setting allowed; ExtraTrees and BuildScripts
    inside the BSP."""
    out = []
    for section, key, value, n in settings(text):
        if value is None:
            out.append(f"mkosi.conf:{n}: {key!r} is not a setting")
            continue
        if section is None or key not in ALLOWED.get(section, set()):
            out.append(f"mkosi.conf:{n}: [{section}] {key}= is not a setting a BSP may make")
            continue
        if key == "ExtraTrees":
            for tree in entries(value):
                path = (bsp_dir / tree.split(":")[0]).resolve()
                if not path.is_dir() or bsp_dir.resolve() not in (path, *path.parents):
                    out.append(f"mkosi.conf:{n}: ExtraTrees={tree} is not a folder of this BSP")
        if key == "BuildScripts":
            for script in entries(value):
                path = (bsp_dir / script).resolve()
                if not path.is_file() or bsp_dir.resolve() not in path.parents:
                    out.append(f"mkosi.conf:{n}: BuildScripts={script} is not a file of this BSP")
    return out


def tree(bsp_dir, units, modes):
    """Problems of the BSP's tree: provided units present, boot modes matching, OS files untouched."""
    root, out = bsp_dir / "tree", []
    for u in units:
        if not (root / UNIT_DIR / u).is_file():
            out.append(f"tree: provides {u} but {UNIT_DIR}/{u} is missing")
    found = {p.name for p in (root / MODES_DIR).glob("*")} if (root / MODES_DIR).is_dir() else set()
    for m in sorted(set(modes) ^ found):
        out.append(f"tree: boot mode {m} is {'listed but missing' if m in modes else 'present but not listed'}")
    for m in sorted(set(modes) & found):
        if not (root / MODES_DIR / m).stat().st_mode & 0o111:
            out.append(f"tree: {MODES_DIR}/{m} is not executable")
    if root.is_dir():
        for p in root.rglob("*"):
            rel = p.relative_to(root).as_posix()
            if any(rel == o.rstrip("/") or rel.startswith(o) for o in OS_OWNED):
                out.append(f"tree: {rel} belongs to the OS")
    return out


def bsp_units(bsp_dir):
    """The unit names a BSP's tree defines."""
    d = bsp_dir / "tree" / UNIT_DIR
    return {p.name for p in d.iterdir() if not p.name.endswith(".d")} if d.is_dir() else set()


def image_leaks(image_dir, names):
    """Lines of the image definition that name a BSP unit outside the contract."""
    out, private = [], names - CONTRACT_UNITS
    for p in sorted(image_dir.rglob("*")):
        if not p.is_file() or "mkosi.output" in p.parts or "mkosi.cache" in p.parts:
            continue
        try:
            text = p.read_text()
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for u in private:
                if u in line:
                    out.append(f"{p}:{n}: the OS names the board's unit {u}")
    return out


def check(bsp_dir):
    """Every problem of one BSP directory."""
    bsp_dir = Path(bsp_dir)
    if not (bsp_dir / "bsp.toml").is_file() or not (bsp_dir / "mkosi.conf").is_file():
        return [f"{bsp_dir}: a BSP has bsp.toml and mkosi.conf"]
    try:
        data = tomllib.loads((bsp_dir / "bsp.toml").read_text())
    except tomllib.TOMLDecodeError as e:
        return [f"bsp.toml: {e}"]
    provides = data.get("provides", {})
    out = manifest(data) + mkosi((bsp_dir / "mkosi.conf").read_text(), bsp_dir)
    out += tree(bsp_dir, provides.get("units", []), provides.get("boot_modes", []))
    return [f"{bsp_dir}: {p}" if not p.startswith(str(bsp_dir)) else p for p in out]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("bsps", nargs="+", type=Path)
    ap.add_argument("--image", type=Path, help="the image definition, checked for BSP unit names")
    a = ap.parse_args(argv)
    problems = []
    for b in a.bsps:
        problems += check(b)
    if a.image:
        problems += image_leaks(a.image, set().union(*(bsp_units(b) for b in a.bsps)))
    for p in problems:
        print(p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
