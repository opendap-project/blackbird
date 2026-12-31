#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Units are enabled by presets only (BP-42): no build script of the image definition or of the root's board
support packages enables a unit, and every unit with an [Install] section that a tree installs is enabled by a
preset shipped by the same side (the image's trees, its packages' trees, or the BSP's own tree)."""
import configparser
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
IMAGE = ROOT / "os/image"
BSPS = [ROOT / "emulator/export/bsp"]
UNITS = "usr/lib/systemd/system"
PRESETS = "usr/lib/systemd/system-preset"


def image_trees():
    """The image definition's trees: every concern's mkosi.extra, and the ExtraTrees= its concerns name."""
    trees = sorted(IMAGE.glob("mkosi.conf.d/*/mkosi.extra"))
    for conf in sorted(IMAGE.glob("mkosi.conf.d/*/mkosi.conf")):
        text = conf.read_text()
        for m in re.finditer(r"^ExtraTrees=(.*(?:\n[ \t]+\S.*)*)", text, re.M):
            for entry in m.group(1).split():
                trees.append((conf.parent / entry.split(":")[0]).resolve())
    return trees


def installed(trees):
    """{unit name: has [Install]} and the enabled names of every preset, over `trees`."""
    units, enabled = {}, set()
    for tree in trees:
        for unit in sorted((tree / UNITS).glob("*")) if (tree / UNITS).is_dir() else []:
            if unit.is_file() and not unit.name.endswith(".d"):
                units[unit.name] = bool(re.search(r"^\[Install\]", unit.read_text(), re.M))
        for preset in sorted((tree / PRESETS).glob("*.preset")) if (tree / PRESETS).is_dir() else []:
            enabled |= set(re.findall(r"^enable\s+(\S+)", preset.read_text(), re.M))
    return units, enabled


class Presets(unittest.TestCase):
    def test_no_build_script_enables_a_unit(self):
        scripts = [*IMAGE.rglob("*.chroot"), *(s for b in BSPS for s in b.rglob("*.chroot"))]
        self.assertTrue(scripts)
        for s in scripts:
            with self.subTest(script=str(s.relative_to(ROOT))):
                self.assertNotRegex(s.read_text(), r"systemctl\s+(--\S+\s+)*enable\b")

    def test_the_image_trees_exist(self):
        for tree in image_trees():
            with self.subTest(tree=str(tree)):
                self.assertTrue(tree.is_dir())

    def test_every_installable_unit_of_the_image_has_its_preset(self):
        units, enabled = installed(image_trees())
        self.assertIn("blackbird-composer.service", units)
        for name, has_install in units.items():
            if has_install:
                with self.subTest(unit=name):
                    self.assertIn(name, enabled)
        # The board's device description is a BSP unit the image enables by its contract name.
        self.assertIn("blackbird-device-description.service", enabled)

    def test_every_installable_unit_of_a_bsp_has_the_bsp_s_preset(self):
        for bsp in BSPS:
            units, enabled = installed([bsp / "tree"])
            image_enabled = installed(image_trees())[1]
            for name, has_install in units.items():
                if has_install:
                    with self.subTest(bsp=bsp.name, unit=name):
                        self.assertIn(name, enabled | (image_enabled & {"blackbird-device-description.service"}))

    def test_enablement_symlinks_are_gone(self):
        for tree in [*image_trees(), *(b / "tree" for b in BSPS)]:
            with self.subTest(tree=str(tree)):
                self.assertEqual(list(tree.rglob("*.wants")), [])


if __name__ == "__main__":
    unittest.main()
