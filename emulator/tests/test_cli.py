"""cli: the command standard's contract (§5): errors with a code, a hint and a fix; --dry-run changes nothing."""
import contextlib
import io
import json
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "lib"))
from odap_vdev import cli  # noqa: E402
from odap_vdev.instance import InstanceError  # noqa: E402


def call(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        status = cli.main(argv)
    return status, out.getvalue(), err.getvalue()


class DryRun(unittest.TestCase):
    def test_a_command_that_changes_state_says_what_it_would_do_and_does_nothing(self):
        for argv in (["stop"], ["start"], ["input", "tap", "1", "2"], ["power", "battery", "40"], ["sd", "eject"],
                     ["ssh", "true"], ["screen", "capture", "x.png"]):
            with self.subTest(argv=argv), mock.patch.object(cli, "Instance") as inst:
                status, out, err = call(["--dry-run", *argv])
                self.assertEqual(status, 0)
                self.assertIn("--dry-run: nothing changed", err)
                inst.assert_not_called()

    def test_a_read_only_command_runs_under_dry_run(self):
        status, out, _ = call(["--dry-run", "models", "--json"])
        self.assertEqual(status, 0)
        json.loads(out)

    def test_reading_a_setting_is_not_a_change(self):
        self.assertFalse(cli.changes(cli.parser().parse_args(["power", "battery"])))
        self.assertTrue(cli.changes(cli.parser().parse_args(["power", "battery", "40"])))
        self.assertFalse(cli.changes(cli.parser().parse_args(["status"])))


class Errors(unittest.TestCase):
    def test_a_failure_carries_a_dotted_code_a_hint_and_a_fix(self):
        with mock.patch.object(cli, "run", side_effect=InstanceError("virtual-t1 is not running")):
            status, out, err = call(["status"])
        self.assertEqual(status, 1)
        self.assertIn("odap-vdev: error device.unavailable: virtual-t1 is not running", err)
        self.assertIn("  hint: ", err)
        self.assertIn("  fix: odap-vdev ", err)
        self.assertEqual(out, "")

    def test_under_json_the_error_is_a_document_on_stdout(self):
        with mock.patch.object(cli, "run", side_effect=ValueError("bad level")):
            status, out, _ = call(["status", "--json"])
        self.assertEqual(status, 2)
        doc = json.loads(out)
        self.assertEqual(doc["schema"], "opendap.error/v1")
        self.assertEqual(doc["error"]["code"], "input.invalid")
        self.assertTrue(doc["error"]["hint"] and doc["error"]["fix"])


if __name__ == "__main__":
    unittest.main()
