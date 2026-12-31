#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Modules that a board support package's build scripts install are registered before mkosi filters the modules.

With KernelModulesExclude= set, mkosi resolves every module by name with modinfo before it runs depmod itself, so
a module missing from modules.dep stops the build ("modinfo: ERROR: Module test-power not found", the first disk
build after BP-41). The image definition registers them in a post-installation script, which mkosi runs after it
copies the build scripts' output and before the filter."""
import os
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
IMAGE = ROOT / "os/image"
BSPS = [ROOT / "emulator/export/bsp"]


def conf(path):
    return path.read_text() if path.is_file() else ""


def applies_to_disk(text):
    """A concern without [Match], or one that matches the disk profile."""
    match = re.search(r"^\[Match\](.*?)(?=^\[|\Z)", text, re.M | re.S)
    return not match or re.search(r"^Profiles=.*\bdisk\b", match.group(1), re.M)


def concerns():
    return [(d, conf(d / "mkosi.conf")) for d in sorted(IMAGE.glob("mkosi.conf.d/*")) if d.is_dir()]


class ModulesRegistered(unittest.TestCase):
    def test_bsp_build_scripts_exist_and_the_image_filters_modules(self):
        # The case this guards: a BSP builds modules and the image filters modules by name.
        self.assertTrue(any(re.search(r"^BuildScripts=", conf(b / "mkosi.conf"), re.M) for b in BSPS))
        self.assertTrue(any(re.search(r"^KernelModulesExclude=", text, re.M) for _, text in concerns()))

    def test_a_disk_concern_runs_depmod_after_the_build_scripts(self):
        scripts = []
        for d, text in concerns():
            if not applies_to_disk(text):
                continue
            for m in re.finditer(r"^PostInstallationScripts=(.*(?:\n[ \t]+\S.*)*)", text, re.M):
                scripts += [d / s for s in m.group(1).split()]
        depmod = [s for s in scripts if s.is_file() and re.search(r"^\s*depmod -a\b", s.read_text(), re.M)]
        self.assertTrue(depmod, f"no post-installation script runs depmod -a: {scripts}")
        for s in depmod:
            self.assertTrue(os.access(s, os.X_OK), f"{s} is not executable")

    @unittest.skipIf(pathlib.Path("/usr/lib/modules").exists(), "the host has kernel modules")
    def test_the_script_passes_an_output_without_a_kernel(self):
        script = IMAGE / "mkosi.conf.d/20-kernel/depmod.postinst.chroot"
        r = subprocess.run(["sh", str(script)], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr), (0, ""))


if __name__ == "__main__":
    unittest.main()
