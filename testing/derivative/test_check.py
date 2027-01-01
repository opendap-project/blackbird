#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests of the derivative build check (check.py) without the build VM: where the devkit is, the template
filled in, and the identity read from an OCI image layout."""

import hashlib
import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402


def oci_layout(folder, os_release):
    """A one-layer OCI image layout whose layer holds usr/lib/os-release."""
    blobs = folder / "blobs/sha256"
    blobs.mkdir(parents=True)

    def put(data):
        digest = hashlib.sha256(data).hexdigest()
        (blobs / digest).write_bytes(data)
        return f"sha256:{digest}"

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        info = tarfile.TarInfo("./usr/lib/os-release")
        info.size = len(os_release)
        tar.addfile(info, io.BytesIO(os_release))
    layer = put(buf.getvalue())
    manifest = put(json.dumps({"layers": [{"digest": layer}]}).encode())
    (folder / "index.json").write_text(json.dumps({"manifests": [{"digest": manifest}]}))


class Check(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def test_the_devkit_from_the_variable_then_from_the_workspace_manifest(self):
        self.assertEqual(check.devkit_dir({"ODAP_DEVKIT_DIR": "/d"}, self.tmp), Path("/d"))
        (self.tmp / "ws/public/blackbird").mkdir(parents=True)
        (self.tmp / "ws/manifest.toml").write_text(
            'schema = "opendap.workspace-manifest/v1"\n\n[[repository]]\npath = "public/devkit"\n'
            'repository = "opendap-project/devkit"\nvisibility = "public"\n')
        self.assertEqual(check.devkit_dir({}, self.tmp / "ws/public/blackbird"), self.tmp / "ws/public/devkit")
        self.assertIsNone(check.devkit_dir({}, Path("/")))

    def test_the_template_points_at_this_checkout(self):
        (self.tmp / "t").mkdir()
        (self.tmp / "t/mkosi.conf").write_text("[Include]\nInclude={{blackbird}}/os/image\n")
        check.instantiate(self.tmp / "t", self.tmp / "w", Path("/bb"))
        self.assertEqual((self.tmp / "w/mkosi.conf").read_text(), "[Include]\nInclude=/bb/os/image\n")

    def test_the_identity_is_read_from_the_image_and_checked(self):
        oci_layout(self.tmp / "oci", b'NAME="Example OS"\nID=example\nID_LIKE="blackbird debian"\n')
        fields = check.os_release(self.tmp / "oci")
        self.assertEqual(check.identity_failures(fields), [])
        self.assertEqual(check.identity_failures({"NAME": "Blackbird OS", "ID": "example", "ID_LIKE": "debian"}),
                         ["NAME is 'Blackbird OS', expected 'Example OS'", "ID_LIKE 'debian' does not name blackbird"])

    def test_the_check_result_carries_both_results(self):
        doc = check.check_result([check.result("derivative/build", [], "/w")], "abc", "2026-12-31T00:00:00Z")
        self.assertEqual(doc["schema"], "opendap.check-result/v1")
        self.assertEqual(doc["results"][0]["verdict"], "pass")

    def test_the_devkit_template_names_what_the_check_reads(self):
        devkit = check.devkit_dir()
        if not devkit or not (devkit / "templates/derivative").is_dir():
            self.skipTest("no devkit checkout in this workspace")
        template = devkit / "templates/derivative"
        self.assertIn("{{blackbird}}", (template / "mkosi.conf").read_text())
        self.assertIn(f"Output={check.OUTPUT}", (template / "mkosi.profiles/oci/mkosi.conf").read_text())
        identity = (template / "identity.env").read_text()
        self.assertIn(f"OS_NAME={check.IDENTITY['NAME']}", identity)
        self.assertIn(f"OS_ID={check.IDENTITY['ID']}", identity)


    def test_the_derivative_builds_with_the_developers_command_in_the_maintainers_vm(self):
        # The release stage builds it as a developer does (opendap image build, HL-142), in the image build VM
        # that already mounts the workspace, unless OPENDAP_BUILD_VM names another.
        argv, env = check.build_command({})
        self.assertEqual(argv, ["opendap", "image", "build", "oci", "--dir", str(check.WORK), "--json"])
        self.assertEqual(env["OPENDAP_BUILD_VM"], "blackbird-os-build")
        self.assertEqual(check.build_command({"OPENDAP_BUILD_VM": "mine"})[1]["OPENDAP_BUILD_VM"], "mine")

if __name__ == "__main__":
    unittest.main()
