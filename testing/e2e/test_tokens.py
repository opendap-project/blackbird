# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""tokens.py: the design tokens the scenarios look for, from Blackbird UI's published tokens."""
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import tokens  # noqa: E402


class Tokens(unittest.TestCase):
    def test_the_focus_ring_keeps_its_colour(self):
        # The value device.py typed by hand before it read the token.
        self.assertEqual(tokens.colour("focus"), (255, 135, 77))

    def test_reads_a_colour_and_refuses_a_missing_one(self):
        with tempfile.NamedTemporaryFile("w", suffix=".css") as f:
            f.write(":root {\n  --focus: #FF874D;\n  --bg: #111315;\n}\n")
            f.flush()
            self.assertEqual(tokens.colour("bg", pathlib.Path(f.name)), (17, 19, 21))
            with self.assertRaises(KeyError):
                tokens.colour("nope", pathlib.Path(f.name))

    def test_finds_its_folders_in_this_checkout(self):
        self.assertTrue((tokens.folder("emulator") / "runner/src").is_dir())

    def test_a_folder_in_the_same_checkout(self):
        with tempfile.TemporaryDirectory() as d:
            top = pathlib.Path(d) / "blackbird"
            for sub in (".git", "ui", "testing/e2e"):
                (top / sub).mkdir(parents=True)
            self.assertEqual(tokens.folder("ui", top / "testing/e2e"), top / "ui")

    def test_a_folder_under_the_variable_and_never_from_a_workspace_list(self):
        with tempfile.TemporaryDirectory() as d:
            ws = pathlib.Path(d)
            (ws / "public/blackbird/emulator").mkdir(parents=True)
            (ws / "bb/emulator").mkdir(parents=True)
            (ws / "public/other").mkdir()
            (ws / "repos.tsv").write_text("path\trepository\npublic/blackbird\topendap-project/blackbird\n")
            old = os.environ.pop("ODAP_BLACKBIRD_DIR", None)
            try:
                with self.assertRaises(SystemExit):
                    tokens.folder("emulator", ws / "public/other")
                os.environ["ODAP_BLACKBIRD_DIR"] = str(ws / "bb")
                self.assertEqual(tokens.folder("emulator", ws / "public/other"), ws / "bb/emulator")
            finally:
                os.environ.pop("ODAP_BLACKBIRD_DIR", None)
                if old is not None:
                    os.environ["ODAP_BLACKBIRD_DIR"] = old


if __name__ == "__main__":
    unittest.main()
