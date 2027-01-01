#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""The image's slim step (OS-021) finds its one rule set, the dpkg path filters, whether os/image is built
directly or included by a derivative (BP-41, BP-61). mkosi (25) runs a post-installation script with the
build sources at /work/src ($SRCDIR: the folder mkosi was invoked from, a derivative's own when it includes
os/image) and the script itself at /work/postinst, so neither says where os/image is. A script without the
.chroot suffix runs in mkosi's sandbox, where the sandbox trees (mkosi.sandbox/) are copied to / and the
image is at $BUILDROOT: the rules are at /etc/dpkg/dpkg.cfg.d/ there, as dpkg reads them.

The tests run the script as mkosi lays it out, with the sandbox's /etc given through BLACKBIRD_SLIM_RULES."""
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SLIM = ROOT / "os/image/mkosi.conf.d/40-slim"
SANDBOX_RULES = "etc/dpkg/dpkg.cfg.d/01-blackbird-slim"
KEPT = ["usr/share/doc/bash/copyright", "usr/share/locale/locale.alias", "usr/bin/bash", "usr/share/zoneinfo/UTC"]
DROPPED = ["usr/share/doc/bash/README", "usr/share/man/man1/bash.1.gz", "usr/share/locale/de/LC_MESSAGES/bash.mo",
           "usr/share/info/bash.info.gz", "usr/share/lintian/overrides/bash"]


def scripts():
    """The scripts 40-slim's mkosi.conf names."""
    text = (SLIM / "mkosi.conf").read_text()
    return [s for m in re.finditer(r"^PostInstallationScripts=(.*)$", text, re.M) for s in m.group(1).split()]


class Layout(unittest.TestCase):
    def test_one_rule_set_in_the_sandbox_tree(self):
        self.assertTrue((SLIM / "mkosi.sandbox" / SANDBOX_RULES).is_file())

    def test_runs_in_the_sandbox_not_chrooted(self):
        self.assertEqual(scripts(), ["slim.postinst"])
        script = (SLIM / "slim.postinst").read_text()
        self.assertIn("/" + SANDBOX_RULES, script)
        self.assertNotIn("$SRCDIR", script.replace("whose folder is $SRCDIR", ""))


class Run(unittest.TestCase):
    """The script as mkosi runs it: copied to /work/postinst, $SRCDIR somewhere else, the image at $BUILDROOT."""

    def run_as_mkosi(self, srcdir_of):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            sandbox, buildroot, work = tmp / "sandbox", tmp / "buildroot", tmp / "work"
            (sandbox / SANDBOX_RULES).parent.mkdir(parents=True)
            shutil.copy(SLIM / "mkosi.sandbox" / SANDBOX_RULES, sandbox / SANDBOX_RULES)
            for rel in KEPT + DROPPED:
                (buildroot / rel).parent.mkdir(parents=True, exist_ok=True)
                (buildroot / rel).write_text("x")
            (work / "src").mkdir(parents=True)
            srcdir = srcdir_of(work / "src")
            shutil.copy(SLIM / "slim.postinst", work / "postinst")
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            env |= {"BUILDROOT": str(buildroot), "SRCDIR": str(srcdir), "BLACKBIRD_SLIM_RULES": str(sandbox / SANDBOX_RULES)}
            done = subprocess.run(["sh", str(work / "postinst"), "final"], cwd=srcdir, env=env,
                                  capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            for rel in KEPT:
                self.assertTrue((buildroot / rel).exists(), rel)
            for rel in DROPPED:
                self.assertFalse((buildroot / rel).exists(), rel)
            self.assertFalse((buildroot / "usr/share/man").exists(), "empty folders are removed")

    def test_derivative_includes_os_image(self):
        """A derivative's folder is $SRCDIR; it holds no os/image of its own."""
        def derivative(src):
            (src / "mkosi.conf").write_text("[Include]\nInclude=../blackbird/os/image\n")
            return src
        self.run_as_mkosi(derivative)

    def test_os_image_built_directly(self):
        def direct(src):
            shutil.copytree(ROOT / "os/image/mkosi.conf.d/40-slim", src / "mkosi.conf.d/40-slim")
            return src
        self.run_as_mkosi(direct)


if __name__ == "__main__":
    unittest.main()
