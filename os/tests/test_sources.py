#!/usr/bin/env python3
"""The image's Debian mirror has one source: mkosi.conf's Mirror=. Every apt source the image installs
(mkosi.extra, the profiles' trees) names the same mirror, so the packages the build takes and the ones
the device updates from come from one place. The security archive is Debian's own and stays apart."""
import configparser
import pathlib
import re
import unittest

IMAGE = pathlib.Path(__file__).resolve().parents[1] / "image"
SECURITY = "https://security.debian.org/debian-security"


def mirror():
    conf = configparser.ConfigParser(strict=False, interpolation=None)
    conf.optionxform = str
    conf.read(IMAGE / "mkosi.conf")
    return conf["Distribution"]["Mirror"]


def sources():
    """(file, URI) of every deb822 apt source the image installs."""
    for path in sorted(IMAGE.rglob("*.sources")):
        for uri in re.findall(r"^URIs:\s*(.+)$", path.read_text(), re.M):
            for u in uri.split():
                yield path.relative_to(IMAGE), u


class Mirror(unittest.TestCase):
    def test_mkosi_names_the_mirror(self):
        self.assertRegex(mirror(), r"^https://")

    def test_every_apt_source_uses_it(self):
        found = list(sources())
        self.assertTrue(found)
        for path, uri in found:
            with self.subTest(path=str(path)):
                self.assertIn(uri, (mirror(), SECURITY))


if __name__ == "__main__":
    unittest.main()
