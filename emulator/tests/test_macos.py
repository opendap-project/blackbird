"""macos: the app bundle that names the simulator window after the model."""
import pathlib
import plistlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "runner/src"))
from blackbird_emulator import macos, paths  # noqa: E402


class AppBundle(unittest.TestCase):
    def test_the_bundle_links_the_program_and_names_the_model(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(macos.paths, "blackbird_dir", side_effect=paths.NotFound("none")):
            state = pathlib.Path(d)
            link = macos.app_bundle(state, "Virtual T1", "virtual-t1", "/usr/bin/true")
            app = state / "Virtual T1.app"
            self.assertEqual(link, str(app / "Contents/MacOS/true"))
            self.assertEqual(pathlib.Path(link).resolve(), pathlib.Path("/usr/bin/true").resolve())
            info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
            self.assertEqual((info["CFBundleName"], info["CFBundleExecutable"]), ("Virtual T1", "true"))
            self.assertTrue(info["LSAppNapIsDisabled"])
            # Reverse DNS from the project's domain, opendap.cc (RFC 0017 §3).
            self.assertEqual(info["CFBundleIdentifier"], "cc.opendap.emulator.virtual-t1")
            # Again with another program: the old link goes.
            macos.app_bundle(state, "Virtual T1", "virtual-t1", "/bin/sh")
            self.assertEqual([p.name for p in (app / "Contents/MacOS").iterdir()], ["sh"])


if __name__ == "__main__":
    unittest.main()
