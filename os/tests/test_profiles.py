#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Every image profile has one row of inputs in os/image/profiles.toml (HL-142): the table the image builds read,
the developers' `opendap image build` and the maintainers' `odw image build`, so a profile never builds without
its board support package, development key or fonts because a tool's own copy of the table is older."""
import pathlib
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
IMAGE = ROOT / "os/image"
TABLE = IMAGE / "profiles.toml"
KEYS = {"bsp", "dev_key", "fonts"}


def table():
    with open(TABLE, "rb") as f:
        return tomllib.load(f)


class Profiles(unittest.TestCase):
    def test_the_table_is_versioned(self):
        self.assertEqual(table().get("schema"), "opendap.image-profiles/v1")

    def test_one_row_per_profile(self):
        folders = {d.name for d in (IMAGE / "mkosi.profiles").iterdir() if d.is_dir()}
        self.assertEqual(set(table()["profile"]), folders)

    def test_rows_name_existing_inputs(self):
        for name, row in table()["profile"].items():
            with self.subTest(profile=name):
                self.assertLessEqual(set(row), KEYS)
                if "bsp" in row:
                    self.assertTrue((ROOT / row["bsp"] / "mkosi.conf").is_file(), row["bsp"])
                if "fonts" in row:
                    self.assertTrue((ROOT / row["fonts"]).is_dir(), row["fonts"])
                if row.get("dev_key"):
                    self.assertIn("bsp", row, "the development key goes only with the profile's own board")


if __name__ == "__main__":
    unittest.main()
