"""qemu: the runner tells odw qemu's patched QEMU from a stock one by its version line, and builds its sound, LAN and
machine arguments."""
import os
import pathlib
import stat
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "runner/src"))
from unittest import mock  # noqa: E402

from blackbird_emulator import qemu  # noqa: E402


def fake_qemu(folder, first_line):
    path = pathlib.Path(folder) / "qemu-system-aarch64"
    path.write_text(f"#!/bin/sh\necho '{first_line}'\necho 'Copyright (c) 2003-2026 Fabrice Bellard and the QEMU Project developers'\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


class SoundPatches(unittest.TestCase):
    def test_the_patched_build_names_its_patch_set(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(qemu.carries_sound_patches(fake_qemu(d, "QEMU emulator version 11.1.2 (opendap1)")))

    def test_a_stock_qemu_is_not_patched(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(qemu.carries_sound_patches(fake_qemu(d, "QEMU emulator version 11.1.2")))

    def test_another_package_version_is_not_ours(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(qemu.carries_sound_patches(fake_qemu(d, "QEMU emulator version 11.1.2 (Debian 1:11.1.2+ds-1)")))

    def test_a_missing_qemu_is_not_patched(self):
        self.assertFalse(qemu.carries_sound_patches(os.path.join(tempfile.gettempdir(), "no-such-qemu")))


class Arguments(unittest.TestCase):
    def test_sound_follows_the_display(self):
        self.assertEqual(qemu.sound(False, True, "coreaudio"), "coreaudio")
        self.assertEqual(qemu.sound(True, True, "pa"),
                         "dbus,out.mixing-engine=off,in.mixing-engine=off,timer-period=5000")
        self.assertEqual(qemu.sound(True, False, "pa"),
                         "dbus,out.mixing-engine=off,in.fixed-settings=off,timer-period=5000")

    def test_no_lan_without_socket_vmnet_or_under_odap_net_user(self):
        with mock.patch.dict(os.environ, {"OPENDAP_EMULATOR_NET": "user"}):
            self.assertEqual(qemu.lan_prefix(["q"], "m"), (["q"], None))
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"OPENDAP_EMULATOR_LAN_SOCKET": f"{d}/none"}), \
                mock.patch.object(qemu.os, "access", return_value=False):
            os.environ.pop("OPENDAP_EMULATOR_NET", None)
            self.assertEqual(qemu.lan_prefix(["env", "q"], "m"), (["env", "q"], None))

    def test_the_lan_goes_through_socket_vmnet_with_the_board_s_mac(self):
        import socket
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            path = f"{d}/s"
            sock = socket.socket(socket.AF_UNIX)
            sock.bind(path)
            self.addCleanup(sock.close)
            with mock.patch.dict(os.environ, {"OPENDAP_EMULATOR_LAN_SOCKET": path}), mock.patch.object(qemu.os, "access", return_value=True):
                os.environ.pop("OPENDAP_EMULATOR_NET", None)
                argv, lan = qemu.lan_prefix(["q"], "52:54:00:0d:a1:01")
                self.assertEqual(qemu.lan_prefix(["q"], None), (["q"], None), "no LAN address, no LAN NIC")
        self.assertEqual(lan, path)
        self.assertEqual(argv[:3], ["/opt/socket_vmnet/bin/socket_vmnet_client", path, "q"])
        self.assertEqual(argv[-1], "virtio-net-pci,netdev=lan,mac=52:54:00:0d:a1:01")

    def test_machine_arguments(self):
        argv = qemu.machine("Virtual T1", "hvf", "fw.fd", "vars.fd", "d.toml", ["-display", "dbus"], 0, "q.sock",
                            "w.sock", "c.log")
        self.assertEqual(argv[:4], ["-name", "Virtual T1", "-accel", "hvf"])
        self.assertIn("name=opt/cc.opendap/device-description,file=d.toml", argv)
        self.assertEqual([argv[i + 1] for i, a in enumerate(argv) if a == "-qmp"],
                         ["unix:q.sock,server=on,wait=off", "unix:w.sock,server=on,wait=off"])
        self.assertEqual(argv[-2:], ["-serial", "file:c.log"])


if __name__ == "__main__":
    unittest.main()
