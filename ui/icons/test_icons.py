# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: MPL-2.0
"""icons: the catalogue is data (catalogue.toml) and the family's version is stated once (vendor VERSION)."""
import importlib.util
import pathlib
import sys
import tomllib
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# Loaded by its path: run from ui/, the name `icons` is this folder.
_spec = importlib.util.spec_from_file_location("icons_tool", HERE / "icons.py")
icons = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(icons)


class SingleSources(unittest.TestCase):
    def test_the_version_is_the_vendored_pin(self):
        pin = tomllib.loads((icons.VENDOR / "VERSION").read_text())
        self.assertEqual(icons.vendored_version(), pin["version"])
        self.assertIn(f"-{pin['version']}.tgz", pin["tarball"])
        self.assertNotIn("version", tomllib.loads((icons.HERE / "map.toml").read_text())["base"])

    def test_every_source_carries_that_version(self):
        sources = {g[5] for g in icons.glyphs() if g[5] != "opendap"}
        self.assertTrue(sources)
        self.assertTrue(all(s.endswith(f"@{icons.vendored_version()}") for s in sources))

    def test_names_are_unique_and_labelled(self):
        names = [n for n, *_ in icons.CATALOGUE] + [n for n, _ in icons.STATUS]
        self.assertEqual(len(names), len(set(names)))
        self.assertTrue(all(label for *_, label in icons.CATALOGUE + icons.STATUS))


if __name__ == "__main__":
    unittest.main()
