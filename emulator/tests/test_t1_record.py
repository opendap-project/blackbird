"""t1_record: the virtual T1's board layer states the T1 controls and status LED record (t1's product export,
at the tag emulator/component.toml pins), in the device description's form (RFC 0024)."""
import copy
import pathlib
import sys
import tomllib
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "runner/src"))
from blackbird_emulator import t1_record  # noqa: E402

LAYER = HERE.parent / "layers" / "boards" / "virtual-t1-board.toml"

# A small record of the opendap.controls-and-status-led/v1 shape (the keys t1_record reads, with their cells).
RECORD = {
    "schema": "opendap.controls-and-status-led/v1",
    "double_press_ms": 300, "battery_low_percent": 15, "battery_critical_percent": 5, "protected_priority": 1,
    "press": [{"id": "short", "threshold_ms": 500}, {"id": "long", "threshold_ms": 500},
              {"id": "hold", "threshold_ms": 2000}, {"id": "forced-power-off"}],
    "pattern": [{"id": "solid", "pattern": "Solid"},
                {"id": "fast-blink", "pattern": "Fast blink", "period_ms": 250, "on_ms": 125},
                {"id": "single-pulse", "pattern": "Single pulse", "on_ms": 100}],
    "state": [{"id": "fault", "priority": 1, "colour": "Red", "pattern": "Fast blink", "pattern_id": "fast-blink"},
              {"id": "activity", "priority": 2, "colour": "White", "pattern": "Single pulse",
               "pattern_id": "single-pulse", "every_ms": 3000},
              {"id": "developer", "priority": 3, "colour": "Any", "pattern": "Any"},
              {"id": "normal", "colour": "Off", "pattern": "—"}],
}


class DescriptionForm(unittest.TestCase):
    def test_the_record_in_the_descriptions_form(self):
        form = t1_record.description_form(RECORD)
        self.assertEqual(form["presses"], {"long_ms": 500, "hold_ms": 2000, "double_ms": 300})
        led = form["status_led"]
        self.assertEqual((led["battery_low_percent"], led["battery_critical_percent"], led["protected_priority"]),
                         (15, 5, 1))
        self.assertEqual(led["patterns"], [{"id": "solid"}, {"id": "fast-blink", "period_ms": 250, "on_ms": 125},
                                           {"id": "single-pulse", "on_ms": 100}])
        self.assertEqual(led["states"], [
            {"id": "fault", "priority": 1, "color": "red", "pattern": "fast-blink"},
            {"id": "activity", "priority": 2, "color": "white", "pattern": "single-pulse", "every_ms": 3000},
            {"id": "developer", "priority": 3},
        ])

    def test_a_layer_that_states_the_record_passes(self):
        layer = t1_record.description_form(RECORD)
        self.assertEqual(t1_record.errors(layer, RECORD), [])

    def test_every_difference_is_named(self):
        layer = copy.deepcopy(t1_record.description_form(RECORD))
        layer["presses"]["hold_ms"] = 2500
        layer["status_led"]["states"][1]["every_ms"] = 4000
        del layer["status_led"]["patterns"][0]
        errs = t1_record.errors(layer, RECORD)
        self.assertEqual(len(errs), 3, errs)
        self.assertTrue(any("presses.hold_ms" in e and "2500" in e and "2000" in e for e in errs), errs)
        self.assertTrue(any("activity" in e and "every_ms" in e for e in errs), errs)
        self.assertTrue(any("solid" in e for e in errs), errs)

    def test_a_missing_section_is_named(self):
        self.assertEqual(t1_record.errors({}, RECORD), ["presses: missing", "status_led: missing"])

    def test_another_schema_is_refused(self):
        with self.assertRaises(ValueError):
            t1_record.description_form({**RECORD, "schema": "opendap.controls-and-status-led/v2"})

    def test_the_board_layer_has_both_sections(self):
        layer = tomllib.loads(LAYER.read_text())
        self.assertEqual(set(t1_record.SECTIONS) - set(layer), set())


if __name__ == "__main__":
    unittest.main()
