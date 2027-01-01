#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: GPL-3.0-or-later
"""The release stage's derivative build (OS-028): the devkit's derivative template, pointed at this checkout's
Blackbird OS, built as a developer builds it, with `opendap image build oci` (HL-142: the oci profile needs no
board support package and no key), then its identity read back from the image: a derivative keeps building on
each release.

The template comes from the devkit root: ODAP_DEVKIT_DIR, else the workspace manifest above this checkout.
It is copied to target/derivative, inside the workspace, which the maintainers' image build VM
(blackbird-os-build) mounts at the same path: the build runs there unless OPENDAP_BUILD_VM names another VM.
Prints an opendap.check-result/v1 document with --json (results derivative/build and derivative/identity,
level V3) and the progress on stderr; exit 0 pass, 1 fail, 2 usage or no devkit.

  testing/derivative/check.py [--json] [--dry-run]
"""

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tomllib
from pathlib import Path

# Never inherit a hook's GIT_* variables (HL-64): the git that names the tested commit would read another repository.
for _k in [k for k in os.environ if k.startswith("GIT_")]:
    del os.environ[_k]

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "target/derivative"
# What the template's identity.env and mkosi.profiles/oci name (devkit templates/derivative).
OUTPUT = "example-os-oci"
IDENTITY = {"NAME": "Example OS", "ID": "example"}
BASED_ON = "blackbird"


def devkit_dir(env=os.environ, start=ROOT):
    """The devkit root: ODAP_DEVKIT_DIR, else the manifest row of opendap-project/devkit in the first
    workspace manifest above `start`; None when neither is there."""
    if env.get("ODAP_DEVKIT_DIR"):
        return Path(env["ODAP_DEVKIT_DIR"]).expanduser()
    for d in start.parents:
        manifest = d / "manifest.toml"
        if manifest.is_file():
            data = tomllib.loads(manifest.read_text())
            if data.get("schema") == "opendap.workspace-manifest/v1":
                row = next((r for r in data.get("repository", []) if r["repository"] == "opendap-project/devkit"), None)
                return d / row["path"] if row else None
    return None


def instantiate(template, work=WORK, blackbird=ROOT):
    """Copies the template to `work` and fills its {{blackbird}} variable with this checkout's path."""
    shutil.copytree(template, work)
    conf = work / "mkosi.conf"
    conf.write_text(conf.read_text().replace("{{blackbird}}", str(blackbird)))


def os_release(oci):
    """The /usr/lib/os-release fields of an OCI image layout folder, from its layers (last one wins)."""
    index = json.loads((oci / "index.json").read_text())
    blob = lambda digest: oci / "blobs" / Path(*digest.split(":"))  # noqa: E731
    manifest = json.loads(blob(index["manifests"][0]["digest"]).read_text())
    fields = {}
    for layer in manifest["layers"]:
        text = layer_file(blob(layer["digest"]), "usr/lib/os-release")
        if text is not None:
            fields = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
    return {k: v.strip('"') for k, v in fields.items()}


def layer_file(path, name):
    """A file's text from a layer tarball, or None: Python's tarfile for gzip, xz and bzip2, the system's tar
    (bsdtar on macOS, GNU tar with zstd) for a zstd layer, which this Python cannot open."""
    try:
        with tarfile.open(path) as tar:
            member = next((m for m in tar.getmembers() if m.name.removeprefix("./") == name), None)
            return tar.extractfile(member).read().decode() if member else None
    except tarfile.ReadError:
        for member in (name, f"./{name}"):
            r = subprocess.run(["tar", "-xOf", str(path), member], capture_output=True)
            if r.returncode == 0:
                return r.stdout.decode()
        return None


def identity_failures(fields):
    out = [f"{k} is {fields.get(k)!r}, expected {v!r}" for k, v in IDENTITY.items() if fields.get(k) != v]
    if BASED_ON not in fields.get("ID_LIKE", "").split():
        out.append(f"ID_LIKE {fields.get('ID_LIKE')!r} does not name {BASED_ON}")
    return out


def result(id_, failures, evidence):
    return {"id": id_, "level": "V3", "verdict": "fail" if failures else "pass",
            "message": "; ".join(failures) or "as expected", "evidence": [str(evidence)]}


def check_result(results, commit, generated):
    return {"schema": "opendap.check-result/v1", "tool": {"name": "blackbird testing/derivative"},
            "subject": {"repo": "blackbird", "path": "testing/derivative", **({"commit": commit} if commit else {}),
                        "variant": "devkit templates/derivative, oci"},
            "generated": generated, "results": results}


# The maintainers' image build VM (tools env/build-vm.yaml), which mounts the workspace.
BUILD_VM = "blackbird-os-build"


def build_command(env=os.environ):
    """The developers' image build of the derivative, and the variables it runs with."""
    argv = ["opendap", "image", "build", "oci", "--dir", str(WORK), "--json"]
    return argv, {**env, "OPENDAP_BUILD_VM": env.get("OPENDAP_BUILD_VM") or BUILD_VM}


def build(dry_run=False):
    argv, env = build_command()
    print(f"+ OPENDAP_BUILD_VM={env['OPENDAP_BUILD_VM']} " + " ".join(argv), file=sys.stderr)
    if dry_run:
        return 0
    try:
        return subprocess.run(argv, env=env, stdout=sys.stderr).returncode
    except FileNotFoundError:
        print("derivative: no opendap command on PATH (the host CLI)", file=sys.stderr)
        return 127


def vm(*command, dry_run=False):
    argv = ["odw", "image", "vm", "shell", "--", *command]
    print("+ " + " ".join(argv), file=sys.stderr)
    return 0 if dry_run else subprocess.run(argv, stdout=sys.stderr).returncode


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--json", action="store_true", help="print the check-result on stdout")
    p.add_argument("--dry-run", action="store_true", help="print the build's commands and build nothing")
    a = p.parse_args()
    devkit = devkit_dir()
    template = devkit and devkit / "templates/derivative"
    if not template or not (template / "mkosi.conf").is_file():
        print("derivative: no devkit templates/derivative (set ODAP_DEVKIT_DIR, or run in the workspace)", file=sys.stderr)
        return 2
    if WORK.exists():  # mkosi's outputs belong to root inside the VM
        vm("sudo", "rm", "-rf", str(WORK), dry_run=a.dry_run)
    if a.dry_run:
        build(dry_run=True)
        return 0
    instantiate(template)
    built = build() == 0
    results = [result("derivative/build", [] if built else ["opendap image build oci failed"], WORK)]
    if built:
        try:
            failures = identity_failures(os_release(WORK / "mkosi.output" / OUTPUT))
        except (OSError, KeyError, ValueError, tarfile.TarError) as e:
            failures = [f"cannot read the image's os-release: {e}"]
        results.append(result("derivative/identity", failures, WORK / "mkosi.output" / OUTPUT))
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short=12", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    generated = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc = check_result(results, commit, generated)
    for r in results:
        print(f"{'ok  ' if r['verdict'] == 'pass' else 'FAIL'} {r['id']}: {r['message']}", file=sys.stderr)
    if a.json:
        print(json.dumps(doc))
    return 0 if all(r["verdict"] == "pass" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
