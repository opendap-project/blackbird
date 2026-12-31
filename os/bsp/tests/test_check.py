#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests of os/bsp/check.py: a minimal conforming BSP, each way one can break the contract, and the root's own
BSPs (the emulator's) against the image definition."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import check  # noqa: E402

MANIFEST = """schema = "blackbird.bsp/v1"
[bsp]
id = "cc.opendap.test-board"
name = "Test board"
[provides]
units = ["blackbird-device-description.service"]
boot_modes = {modes}
"""


def make(root, modes="[]", conf="[Content]\nExtraTrees=tree\n", files=()):
    (root / "bsp.toml").write_text(MANIFEST.format(modes=modes))
    (root / "mkosi.conf").write_text(conf)
    unit = root / "tree" / check.UNIT_DIR / "blackbird-device-description.service"
    unit.parent.mkdir(parents=True)
    unit.write_text("[Service]\n")
    for f in files:
        (root / "tree" / f).parent.mkdir(parents=True, exist_ok=True)
        (root / "tree" / f).write_text("#!/bin/sh\n")
    return root


def make_again(root, conf):
    (root / "mkosi.conf").write_text(conf)
    return root


class Contract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, **kw):
        return check.check(make(self.dir, **kw))

    def test_a_minimal_bsp_conforms(self):
        self.assertEqual(self.problems(), [])

    def test_settings_outside_the_contract_are_refused(self):
        found = self.problems(conf="[Content]\nExtraTrees=tree\n[Output]\nImageId=other\n")
        self.assertTrue(any("[Output] ImageId=" in p for p in found), found)

    def test_extra_trees_stay_inside_the_bsp(self):
        found = self.problems(conf="[Content]\nExtraTrees=../elsewhere\n")
        self.assertTrue(any("ExtraTrees=../elsewhere" in p for p in found), found)

    def test_board_modules_build_from_the_bsp_own_scripts(self):
        script = self.dir / "scripts" / "module.build.chroot"
        script.parent.mkdir()
        script.write_text("#!/bin/sh\n")
        conf = "[Build]\nWithNetwork=yes\n[Content]\nExtraTrees=tree\nBuildPackages=a\n  b\nBuildScripts=scripts/module.build.chroot\n"
        self.assertEqual(self.problems(conf=conf), [])

    def test_build_scripts_stay_inside_the_bsp(self):
        found = self.problems(conf="[Content]\nExtraTrees=tree\nBuildScripts=../other.build.chroot\n")
        self.assertTrue(any("BuildScripts=../other.build.chroot is not a file of this BSP" in p for p in found), found)

    def test_only_with_network_is_a_build_setting_a_bsp_may_make(self):
        found = self.problems(conf="[Content]\nExtraTrees=tree\n[Build]\nCacheDirectory=/tmp/x\n")
        self.assertTrue(any("[Build] CacheDirectory=" in p for p in found), found)

    def test_every_occurrence_of_a_repeated_setting_is_checked(self):
        conf = "[Content]\nExtraTrees=/etc\n[Content]\nExtraTrees=tree\nKernelModulesInclude=a\n  b\n"
        found = self.problems(conf=conf)
        self.assertEqual(found, [f"{self.dir}: mkosi.conf:2: ExtraTrees=/etc is not a folder of this BSP"])
        found = check.check(make_again(self.dir, "[Content]\nExtraTrees=tree\n[Output]\nImageId=x\n[Content]\n"))
        self.assertTrue(any("mkosi.conf:4: [Output] ImageId=" in p for p in found), found)

    def test_continuation_lines_join_their_value(self):
        self.assertEqual(check.settings("[Content]\nPackages=a\n  b\n# c\nRemoveFiles=/x\n"),
                         [("Content", "Packages", "a\nb", 2), ("Content", "RemoveFiles", "/x", 5)])

    def test_an_indented_line_after_a_header_is_not_a_continuation(self):
        found = self.problems(conf="[Content]\nExtraTrees=tree\n[Output]\n  ImageId=x\n")
        self.assertTrue(any("mkosi.conf:4:" in p and "is not a setting" in p for p in found), found)

    def test_a_fully_indented_file_is_read_as_mkosi_reads_it(self):
        found = self.problems(conf="  [Content]\n  ExtraTrees=tree\n  [Output]\n  ImageId=x\n")
        self.assertTrue(any("[Output] ImageId=" in p for p in found), found)

    def test_list_entries_split_on_commas_too(self):
        found = self.problems(conf="[Content]\nExtraTrees=tree:/,/etc:/x\n")
        self.assertTrue(any("ExtraTrees=/etc:/x is not a folder" in p for p in found), found)

    def test_the_required_unit_must_be_provided_and_present(self):
        make(self.dir)
        (self.dir / "bsp.toml").write_text(MANIFEST.format(modes="[]").replace(
            '"blackbird-device-description.service"', '"blackbird-other.service"'))
        found = check.check(self.dir)
        self.assertTrue(any("required unit" in p for p in found), found)
        self.assertTrue(any("blackbird-other.service is missing" in p for p in found), found)

    def test_boot_modes_match_the_tree_and_run(self):
        mode = f"{check.MODES_DIR}/recovery"
        found = self.problems(modes='["recovery"]', files=[mode])
        self.assertTrue(any("not executable" in p for p in found), found)
        os.chmod(self.dir / "tree" / mode, 0o755)
        self.assertEqual(check.check(self.dir), [])
        (self.dir / "tree" / check.MODES_DIR / "extra").write_text("")
        self.assertTrue(any("extra is present but not listed" in p for p in check.check(self.dir)))

    def test_reserved_modes_and_os_files_are_refused(self):
        found = self.problems(modes='["debug"]', files=["etc/apt/sources.list", f"{check.MODES_DIR}/debug"])
        self.assertTrue(any("boot mode 'debug'" in p for p in found), found)
        self.assertTrue(any("etc/apt/sources.list belongs to the OS" in p for p in found), found)

    def test_the_image_names_only_contract_units(self):
        image = self.dir / "image"
        image.mkdir()
        (image / "a.service").write_text("After=blackbird-device-description.service\n")
        self.assertEqual(check.image_leaks(image, {"blackbird-device-description.service", "blackbird-x.service"}), [])
        (image / "b.sh").write_text("systemctl enable blackbird-x.service\n")
        self.assertEqual(len(check.image_leaks(image, {"blackbird-x.service"})), 1)

    def test_the_schema_file_states_the_same_contract(self):
        schema = json.loads((ROOT / "schemas/bsp.schema.json").read_text())
        self.assertEqual(schema["properties"]["schema"]["const"], check.SCHEMA)
        units = schema["properties"]["provides"]["properties"]["units"]
        self.assertEqual({units["contains"]["const"]}, check.REQUIRED_UNITS)
        modes = schema["properties"]["provides"]["properties"]["boot_modes"]["items"]["not"]["enum"]
        self.assertEqual(set(modes), check.RESERVED_MODES)


class RootBsps(unittest.TestCase):
    def test_the_emulator_bsp_conforms_and_the_image_names_none_of_its_units(self):
        bsp = ROOT / "emulator/export/bsp"
        self.assertEqual(check.check(bsp), [])
        self.assertEqual(check.image_leaks(ROOT / "os/image", check.bsp_units(bsp)), [])


if __name__ == "__main__":
    unittest.main()
