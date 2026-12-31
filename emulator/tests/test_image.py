"""instance.find_image: which Blackbird OS disk image a virtual device boots (os ADR 0014: the profile is disk)."""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "lib"))
from odap_vdev import instance  # noqa: E402


class FindImage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.built = pathlib.Path(tmp.name) / "mkosi.output"
        self.user = pathlib.Path(tmp.name) / "images"
        self.built.mkdir()
        self.user.mkdir()

    def find(self):
        return instance.find_image(self.built, self.user)

    def test_without_any_image_it_names_the_user_disk_image(self):
        self.assertEqual(self.find(), self.user / "blackbird-os-disk.raw")

    def test_the_checkout_build_comes_first_even_while_it_builds(self):
        (self.user / "blackbird-os-disk.raw").write_text("")
        (self.built / "blackbird-os-disk.raw.building").write_text("")
        self.assertEqual(self.find(), self.built / "blackbird-os-disk.raw")

    def test_an_image_from_before_the_rename_is_still_found(self):
        (self.built / "blackbird-os-qemu.raw").write_text("")
        self.assertEqual(self.find(), self.built / "blackbird-os-qemu.raw")
        (self.built / "blackbird-os-disk.raw").write_text("")
        self.assertEqual(self.find(), self.built / "blackbird-os-disk.raw")

    def test_a_user_image_from_before_the_rename_is_still_found(self):
        (self.user / "blackbird-os-qemu.raw").write_text("")
        self.assertEqual(self.find(), self.user / "blackbird-os-qemu.raw")

    def test_no_checkout_looks_only_at_the_user_images(self):
        (self.user / "blackbird-os-disk.raw").write_text("")
        self.assertEqual(instance.find_image(None, self.user), self.user / "blackbird-os-disk.raw")


if __name__ == "__main__":
    unittest.main()
