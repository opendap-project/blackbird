"""board: the runner's side and the board support package's side state the same paths, ranges and MAC addresses,
from one source each: the hardware schema for the ranges, the board layer's runner file for the addresses."""
import json
import pathlib
import re
import sys
import types
import unittest
from unittest import mock

try:
    import jsonschema
except ImportError:
    jsonschema = None

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "runner/src"))
from blackbird_emulator import board, compose, instance  # noqa: E402

BSP = HERE.parent / "export/bsp/tree"
SETTINGS = (BSP / "usr/lib/blackbird/emulator-settings").read_text()
ADAPTER = (HERE.parent / "bsp/hw/src/ipc.rs").read_text()


class Ranges(unittest.TestCase):
    def test_the_schema_gives_the_runner_its_ranges(self):
        self.assertEqual(board.RANGES, {"battery": (0, 100), "light": (0, 100000)})

    def test_the_settings_tool_accepts_the_same_ranges(self):
        for key, (lo, hi) in board.RANGES.items():
            with self.subTest(key=key):
                line = next(x for x in SETTINGS.splitlines() if x.strip().startswith(f"{key}=*)"))
                self.assertRegex(line, rf"-ge {lo} \].*-le {hi} \]")

    def test_the_adapter_keeps_the_same_light(self):
        m = re.search(r"pub const MAX_LUX: u32 = ([0-9_]+);", ADAPTER)
        self.assertEqual(int(m.group(1).replace("_", "")), board.RANGES["light"][1])


class Paths(unittest.TestCase):
    def test_both_sides_name_the_same_places(self):
        self.assertIn(f"power={board.TEST_POWER}\n", SETTINGS)
        self.assertIn(f'pub const DIR: &str = "{board.EMULATOR_RUN}";', ADAPTER)


class Network(unittest.TestCase):
    def test_the_network_files_match_the_board_s_addresses(self):
        net = compose.network(compose.load(compose.model_path("virtual-t1")))
        folder = BSP / "usr/lib/systemd/network"
        for name, key in (("10-emulator-management.network", "management_mac"), ("10-emulator-lan.network", "lan_mac")):
            with self.subTest(name=name):
                self.assertIn(f"MACAddress={net[key]}\n", (folder / name).read_text())

    def test_the_management_link_uses_the_board_s_address(self):
        args = compose.qemu_args(compose.load(compose.model_path("virtual-t1")),
                                 {"run.disk": "d", "run.ssh_port": 1, "host.audio": "a", "run.sound": "s"})
        self.assertIn("virtio-net-pci,netdev=net0,mac=52:54:00:0d:a1:00", args)


class Hardware(unittest.TestCase):
    def test_hw_json_follows_its_schema(self):
        inst = instance.Instance("virtual-t1")
        qmp = mock.Mock()
        qmp.cmd.side_effect = lambda c, **_: [{"qdev": "sd0", "inserted": {}}] if c == "query-block" else "ID: usb1\n"
        out = types.SimpleNamespace(stdout="1\n57\n0 255 0\n300\n0\n", returncode=0)
        with mock.patch.object(inst, "pid", return_value=1), mock.patch.object(instance, "Qmp", return_value=qmp), \
                mock.patch.object(inst, "ssh", return_value=out):
            doc = inst.hardware()
        self.assertEqual((doc["battery"], doc["light"], doc["usb"]), (57, 300, ["usb1"]))
        if jsonschema:
            jsonschema.validate(doc, json.loads(board.HARDWARE_SCHEMA.read_text()))


if __name__ == "__main__":
    unittest.main()
