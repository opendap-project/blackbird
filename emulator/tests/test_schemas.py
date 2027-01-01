"""schemas: the status and frame documents the runner writes follow blackbird's schemas
(blackbird.emulator-status/v1, blackbird.emulator-frame/v2): a fixture of each, a broken copy that
fails, and the runner's own output for every model."""
import copy
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

try:
    import jsonschema
    import referencing
except ImportError:
    jsonschema = None

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "runner/src"))
from blackbird_emulator import compose, instance  # noqa: E402

SCHEMAS = HERE.parents[1] / "schemas"
FIXTURES = HERE / "fixtures/schemas"


def validator(name):
    """The schema's validator, resolving its references to the other schemas of the folder by $id."""
    docs = [json.loads(p.read_text()) for p in SCHEMAS.glob("*.schema.json")]
    registry = referencing.Registry().with_resources(
        (d["$id"], referencing.Resource.from_contents(d)) for d in docs)
    schema = json.loads((SCHEMAS / f"{name}.schema.json").read_text())
    return jsonschema.Draft202012Validator(schema, registry=registry)


@unittest.skipUnless(jsonschema, "jsonschema is not installed")
class Schemas(unittest.TestCase):
    def check(self, name, doc):
        errors = [e.message for e in validator(name).iter_errors(doc)]
        self.assertEqual(errors, [], f"{name}: {errors}")

    def test_the_fixtures_follow_their_schemas(self):
        for name in ("emulator-status", "emulator-frame"):
            with self.subTest(name):
                self.check(name, json.loads((FIXTURES / f"{name}.json").read_text()))

    def test_a_broken_document_fails(self):
        status = json.loads((FIXTURES / "emulator-status.json").read_text())
        status["state"] = "paused"
        self.assertTrue(list(validator("emulator-status").iter_errors(status)))
        frame = json.loads((FIXTURES / "emulator-frame.json").read_text())
        broken = copy.deepcopy(frame)
        del broken["controls"][0]["qcode"]
        self.assertTrue(list(validator("emulator-frame").iter_errors(broken)))
        broken = copy.deepcopy(frame)
        broken["display"]["width_px"] = 0
        self.assertTrue(list(validator("emulator-frame").iter_errors(broken)))

    def test_every_models_frame_follows_the_schema(self):
        for path in sorted((HERE.parent / "models").glob("*.toml")):
            with self.subTest(path.stem):
                frame = compose.frame(compose.load(compose.model_path(path.stem)))
                if frame is not None:
                    self.check("emulator-frame", frame)

    def test_a_stopped_devices_status_follows_the_schema(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"XDG_STATE_HOME": d, "XDG_DATA_HOME": d}):
            self.check("emulator-status", instance.Instance("virtual-t1").status())


if __name__ == "__main__":
    unittest.main()
