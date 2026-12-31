# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: MPL-2.0
"""fonts: fonts.toml is the one list of the vendored fonts; the README's tables and the files follow it."""
import importlib.util
import pathlib
import unittest

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("fonts_tool", HERE / "fonts.py")
fonts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fonts)


class Fonts(unittest.TestCase):
    def test_the_readme_and_the_files_follow_fonts_toml(self):
        self.assertEqual(fonts.main(["--check"]), 0)

    def test_rows_group_the_files_of_one_family_and_source(self):
        table = fonts.files_table([
            {"file": "A.ttf", "family": "F", "source": "S"}, {"file": "B.ttf", "family": "F", "source": "S"},
            {"file": "C.otf", "family": "G", "source": "S"}])
        self.assertIn("| `A.ttf`, `B.ttf` | F | S |", table)
        self.assertIn("| `C.otf` | G | S |", table)

    def test_only_the_companions_list_their_hashes(self):
        table = fonts.hashes_table([{"file": "A.ttf", "sha256": "a", "companion": False},
                                    {"file": "B.otf", "sha256": "b", "companion": True}])
        self.assertNotIn("A.ttf", table)
        self.assertIn("| `B.otf` | `b` |", table)

    def test_render_is_stable(self):
        text = fonts.README.read_text()
        self.assertEqual(fonts.render(text, fonts.fonts()), text)


if __name__ == "__main__":
    unittest.main()
