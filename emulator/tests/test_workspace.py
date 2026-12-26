"""workspace: blackbird's own folders, from the checkout that holds the emulator or ODAP_BLACKBIRD_DIR (BP-22)."""
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "lib"))
from odap_vdev import workspace  # noqa: E402

CLEAN = {k: v for k, v in os.environ.items() if not (k.startswith("ODAP_") and k.endswith("_DIR"))}


class BlackbirdDir(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ws = pathlib.Path(self.tmp.name)
        patcher = mock.patch.dict(os.environ, CLEAN, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def at(self, repo):
        p = mock.patch.object(workspace, "REPO", self.ws / repo)
        p.start()
        self.addCleanup(p.stop)

    def test_a_folder_in_the_same_checkout(self):
        for sub in (".git", "os", "emulator"):
            (self.ws / "blackbird" / sub).mkdir(parents=True)
        self.at("blackbird/emulator")
        self.assertEqual(workspace.blackbird_dir("os"), self.ws / "blackbird/os")

    def test_a_folder_under_the_variable(self):
        (self.ws / "bb/os").mkdir(parents=True)
        (self.ws / "installed").mkdir()
        os.environ["ODAP_BLACKBIRD_DIR"] = str(self.ws / "bb")
        self.at("installed")
        self.assertEqual(workspace.blackbird_dir("os"), self.ws / "bb/os")

    def test_no_workspace_list_is_read(self):
        (self.ws / "public/blackbird/os").mkdir(parents=True)
        (self.ws / "elsewhere").mkdir()
        (self.ws / "repos.tsv").write_text("path\trepository\npublic/blackbird\topendap-project/blackbird\n")
        self.at("elsewhere")
        with self.assertRaises(workspace.NotFound) as e:
            workspace.blackbird_dir("os")
        self.assertIn("ODAP_BLACKBIRD_DIR", str(e.exception))


if __name__ == "__main__":
    unittest.main()
