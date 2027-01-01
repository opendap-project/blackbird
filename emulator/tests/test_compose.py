"""compose: the device description carries the device's controls only; the window's host keys stay runner-side;
a layer's three files follow their schemas, and the controls are placed from the case's keys."""
import json
import pathlib
import sys
import tempfile
import tomllib
import unittest
from unittest import mock

try:
    import jsonschema
except ImportError:  # the runner needs no third-party module; only this check does
    jsonschema = None

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "runner/src"))
from blackbird_emulator import compose  # noqa: E402

EMULATOR = pathlib.Path(__file__).resolve().parent.parent
SCHEMAS = EMULATOR.parent / "schemas"
PART_SCHEMA = {"": "emulator-layer", "runner": "emulator-layer-runner", "window": "emulator-layer-window"}


def schema(name):
    return json.loads((SCHEMAS / f"{name}.schema.json").read_text())


class VirtualT1(unittest.TestCase):
    def setUp(self):
        self.model = compose.load(compose.model_path("virtual-t1"))

    def test_description_has_one_control_per_physical_key(self):
        d = tomllib.loads(compose.description(self.model))
        roles = [c["role"] for c in d["controls"]]
        self.assertEqual(sorted(roles), ["action", "main", "volume-down", "volume-up"])
        self.assertFalse({"KEY_SPACE", "KEY_UP", "KEY_DOWN", "KEY_P"} & {c["code"] for c in d["controls"]})
        self.assertFalse(any("qcode" in c for c in d["controls"]))

    def test_frame_gives_the_window_its_host_keys(self):
        f = compose.frame(self.model)
        self.assertEqual(sorted((k["key"], k["role"]) for k in f["host_keys"]),
                         [("down", "volume-down"), ("p", "main"), ("spc", "action"), ("up", "volume-up")])

    def test_injection_still_finds_one_qcode_per_role(self):
        by_role = {c["role"]: c["qcode"] for c in compose.controls(self.model)}
        self.assertEqual(by_role, {"action": "audioplay", "volume-up": "volumeup", "volume-down": "volumedown", "main": "power"})


    def test_frame_gives_the_window_the_layers_probes(self):
        f = compose.frame(self.model)
        names = [p["name"] for p in f["probes"]]
        self.assertEqual(len(names), len(set(names)), "probe names are unique")
        self.assertTrue({"soc-dac", "mic-adc", "status-led", "ambient-light", "battery"} <= set(names))
        for p in f["probes"]:
            self.assertIn(p["kind"], compose.PROBE_KINDS)
            self.assertIn(p["source"], compose.PROBE_SOURCES)
            self.assertTrue(p["what"])

    def test_description_states_the_t1_presses_and_status_led(self):
        d = tomllib.loads(compose.description(self.model))
        self.assertEqual(d["presses"], {"long_ms": 500, "hold_ms": 2000, "double_ms": 300})
        led = d["status_led"]
        self.assertEqual((led["battery_low_percent"], led["battery_critical_percent"], led["protected_priority"]),
                         (15, 5, 5))
        self.assertEqual([s["priority"] for s in led["states"]], list(range(1, 13)))
        self.assertEqual({p["id"] for p in led["patterns"]},
                         {"solid", "breathing", "slow-blink", "fast-blink", "single-pulse"})

    def test_probes_stay_out_of_the_device_description(self):
        self.assertNotIn("probes", tomllib.loads(compose.description(self.model)))

    def test_controls_are_placed_from_the_case_s_keys(self):
        d = tomllib.loads(compose.description(self.model))
        place = {c["role"]: (c["offset_mm"], c["length_mm"]) for c in d["controls"]}
        # The display's top is 73.44 / 2 above the device centre; a key's length gains its bevel each side.
        self.assertEqual(place, {"action": (10.784, 13.0), "volume-up": (26.9715, 12.275),
                                 "volume-down": (39.5965, 12.275), "main": (18.784, 15.8)})


class Files(unittest.TestCase):
    """Every layer and model file against its schema; compose's tables per file are the schemas'."""

    def test_the_schemas_list_compose_s_tables(self):
        for part, (schema_id, tables) in compose.PARTS.items():
            s = schema(PART_SCHEMA[part])
            self.assertEqual(s["properties"]["schema"]["const"], schema_id)
            self.assertEqual(set(s["properties"]) - {"schema"}, tables, part)
        self.assertEqual(schema("emulator-model")["properties"]["schema"]["const"], compose.MODEL_SCHEMA)

    @unittest.skipIf(jsonschema is None, "jsonschema is not installed")
    def test_every_file_follows_its_schema(self):
        files = sorted((EMULATOR / "layers").rglob("*.toml"))
        self.assertTrue(files)
        for p in files:
            part = p.name.split(".")[1] if p.name.count(".") == 2 else ""
            with self.subTest(p.name):
                jsonschema.validate(tomllib.loads(p.read_text()), schema(PART_SCHEMA[part]))
        for p in sorted((EMULATOR / "models").glob("*.toml")):
            with self.subTest(p.name):
                jsonschema.validate(tomllib.loads(p.read_text()), schema("emulator-model"))

    @unittest.skipIf(jsonschema is None, "jsonschema is not installed")
    def test_the_schemas_are_valid(self):
        for p in SCHEMAS.glob("emulator-*.schema.json"):
            jsonschema.Draft202012Validator.check_schema(json.loads(p.read_text()))


class Split(unittest.TestCase):
    """A layer's files under a temporary root: what each may hold and how they merge."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        (self.root / "layers/faceplates").mkdir(parents=True)
        p = mock.patch.object(compose, "ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)

    def write(self, name, text):
        (self.root / "layers/faceplates" / name).write_text(text)

    LAYER = ('schema = "blackbird.emulator-layer/v1"\n[layer]\nkind = "faceplate"\nid = "f"\nname = "F"\n'
             '[[controls]]\nrole = "main"\nkind = "button"\ncode = "KEY_POWER"\nedge = "right"\n')

    def test_runner_controls_join_the_description_s_by_role(self):
        self.write("f.toml", self.LAYER)
        self.write("f.runner.toml", 'schema = "blackbird.emulator-layer-runner/v1"\n[[controls]]\nrole = "main"\nqcode = "power"\n')
        layer = compose.load_layer("faceplates", "f")
        self.assertEqual(layer["controls"], [{"role": "main", "kind": "button", "code": "KEY_POWER",
                                              "edge": "right", "qcode": "power"}])

    def test_a_table_in_the_wrong_file_is_refused(self):
        self.write("f.toml", self.LAYER + "[qemu]\nargs = []\n")
        with self.assertRaisesRegex(compose.CompositionError, "qemu belong in another file"):
            compose.load_layer("faceplates", "f")

    def test_a_runner_control_needs_its_role(self):
        self.write("f.toml", self.LAYER)
        self.write("f.runner.toml", 'schema = "blackbird.emulator-layer-runner/v1"\n[[controls]]\nrole = "x"\nqcode = "y"\n')
        with self.assertRaisesRegex(compose.CompositionError, "not one of its controls"):
            compose.load_layer("faceplates", "f")

    def test_a_file_with_another_schema_is_refused(self):
        self.write("f.toml", self.LAYER)
        self.write("f.window.toml", 'schema = "blackbird.emulator-layer/v1"\n')
        with self.assertRaisesRegex(compose.CompositionError, "expected 'blackbird.emulator-layer-window/v1'"):
            compose.load_layer("faceplates", "f")

    def test_a_control_with_no_place_and_no_key_is_refused(self):
        layer = tomllib.loads(self.LAYER)
        layer["display"] = {"height_mm": 10.0}
        with self.assertRaisesRegex(compose.CompositionError, "no case key"):
            compose.place_controls([layer])

    def test_a_stated_place_is_kept(self):
        layer = tomllib.loads(self.LAYER)
        layer["controls"][0].update(offset_mm=1.0, length_mm=2.0)
        compose.place_controls([layer])
        self.assertEqual((layer["controls"][0]["offset_mm"], layer["controls"][0]["length_mm"]), (1.0, 2.0))


if __name__ == "__main__":
    unittest.main()
