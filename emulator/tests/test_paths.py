"""paths: blackbird's own folders, from the checkout that holds the emulator, never from a maintainer variable
or a workspace list (BP-22, command standard §9)."""
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "runner/src"))
from blackbird_emulator import paths  # noqa: E402


class BlackbirdDir(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ws = pathlib.Path(self.tmp.name)

    def at(self, emulator):
        p = mock.patch.object(paths, "EMULATOR", self.ws / emulator)
        p.start()
        self.addCleanup(p.stop)

    def test_a_folder_in_the_same_checkout(self):
        for sub in (".git", "os", "emulator"):
            (self.ws / "blackbird" / sub).mkdir(parents=True)
        self.at("blackbird/emulator")
        self.assertEqual(paths.blackbird_dir("os"), self.ws / "blackbird/os")

    def test_the_maintainers_variable_is_not_read(self):
        (self.ws / "bb/os").mkdir(parents=True)
        (self.ws / "installed").mkdir()
        self.at("installed")
        with mock.patch.dict(os.environ, {"ODAP_BLACKBIRD_DIR": str(self.ws / "bb")}), \
                self.assertRaises(paths.NotFound) as e:
            paths.blackbird_dir("os")
        self.assertNotIn("ODAP_", str(e.exception))

    def test_no_workspace_list_is_read(self):
        (self.ws / "public/blackbird/os").mkdir(parents=True)
        (self.ws / "elsewhere").mkdir()
        (self.ws / "repos.tsv").write_text("path\trepository\npublic/blackbird\topendap-project/blackbird\n")
        self.at("elsewhere")
        with self.assertRaises(paths.NotFound):
            paths.blackbird_dir("os")


class StateAndKey(unittest.TestCase):
    def test_state_under_the_emulators_name_and_the_developer_key_variable(self):
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": "/s", "OPENDAP_DEV_KEY": "/k/id"}):
            self.assertEqual(paths.state_dir("virtual-t1"), pathlib.Path("/s/opendap/emulator/virtual-t1"))
            self.assertEqual(paths.dev_key(), pathlib.Path("/k/id"))


if __name__ == "__main__":
    unittest.main()
