"""cli: the command standard's contract (§5): errors with a code, a hint and a fix; --dry-run changes nothing; every
command takes --help and --json; the command reference in the spec is current."""
import contextlib
import io
import json
import pathlib
import sys
import types
import unittest
from unittest import mock

try:
    import jsonschema
except ImportError:
    jsonschema = None

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "runner/src"))
from blackbird_emulator import cli  # noqa: E402
from blackbird_emulator import compose  # noqa: E402
from blackbird_emulator.cli import reference  # noqa: E402
from blackbird_emulator.instance import InstanceError  # noqa: E402

RESULT = json.loads((pathlib.Path(__file__).resolve().parents[2] / "schemas/emulator-result.schema.json").read_text())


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
        self.assertIn("opendap emulator: error device.unavailable: virtual-t1 is not running", err)
        self.assertIn("  hint: ", err)
        self.assertIn("  fix: opendap emulator ", err)
        self.assertEqual(out, "")

    def test_under_json_the_error_is_a_document_on_stdout(self):
        with mock.patch.object(cli, "run", side_effect=ValueError("bad level")):
            status, out, _ = call(["status", "--json"])
        self.assertEqual(status, 2)
        doc = json.loads(out)
        self.assertEqual(doc["schema"], "opendap.error/v1")
        self.assertEqual(doc["error"]["code"], "input.invalid")
        self.assertTrue(doc["error"]["hint"] and doc["error"]["fix"])


def commands():
    """The words of every command that runs."""
    return [words for words, _ in reference._leaves(cli.parser())]


class Conformance(unittest.TestCase):
    def test_every_command_has_help_and_json(self):
        cmds = commands()
        self.assertGreater(len(cmds), 25)
        for words in cmds:
            with self.subTest(words=words):
                with self.assertRaises(SystemExit) as e, contextlib.redirect_stdout(io.StringIO()):
                    cli.parser().parse_args([*words, "--help"])
                self.assertEqual(e.exception.code, 0)
                leaf = next(p for w, p in reference._leaves(cli.parser()) if w == words)
                self.assertIn("--json", {o for a in leaf._actions for o in a.option_strings})

    def test_a_usage_error_exits_2(self):
        for argv in (["no-such-command"], ["input", "tap", "x", "1"], ["power", "charger", "maybe"]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit) as e, \
                    contextlib.redirect_stderr(io.StringIO()):
                cli.main(argv)
            self.assertEqual(e.exception.code, 2)

    def test_ssh_takes_json_before_its_command(self):
        args = cli.parser().parse_args(["ssh", "--json", "--", "true"])
        self.assertTrue(args.json)
        self.assertEqual(args.argv, ["--", "true"])

    def test_the_command_reference_is_current(self):
        self.assertEqual(reference.main(["--check"]), 0)

    def test_the_model_s_commands_print_documents(self):
        for words in (["models"], ["describe"], ["frame"], ["qemu-args", "run.disk=d", "run.ssh_port=1", "host.audio=a", "run.sound=s"]):
            with self.subTest(words=words):
                status, out, _ = call([*words, "--json"])
                self.assertEqual(status, 0)
                json.loads(out)


class FakeDevice:
    """A running device whose shell answers from a table, and whose QEMU records its calls."""

    def __init__(self, answers):
        self.model = compose.load(compose.model_path("virtual-t1"))
        self.name = "Virtual T1"
        self.answers = answers
        self.ran = []
        self.qmp_socket = "q.sock"

    def pid(self):
        return 1

    def ssh(self, *command, check=True):
        line = " ".join(command)
        self.ran.append(line)
        out = next((v for k, v in self.answers.items() if k in line), "")
        return types.SimpleNamespace(stdout=out, stderr="", returncode=0)


class Documents(unittest.TestCase):
    def run_json(self, argv, device, qmp=None):
        with mock.patch.object(cli, "Instance", return_value=device), \
                mock.patch("blackbird_emulator.cli.common.Qmp", return_value=qmp or mock.Mock()), \
                mock.patch("time.sleep"):
            status, out, err = call([*argv, "--json"])
        self.assertEqual(status, 0, err)
        doc = json.loads(out)
        if jsonschema:
            jsonschema.validate(doc, RESULT)
        return doc

    def test_power_light_led_and_ui_report_their_values(self):
        dev = FakeDevice({"test_battery/capacity": "42\n", "test_usb/online": "1\n", "test_battery/status": "Charging\n",
                          "emulator/als": "300\n", "emulator/led": "255 96 0\n", "debug/ui": "1\n"})
        self.assertEqual(self.run_json(["power", "battery"], dev)["battery"], 42)
        doc = self.run_json(["power", "charger"], dev)
        self.assertEqual((doc["charger"], doc["battery_status"]), (True, "charging"))
        self.assertEqual(self.run_json(["light", "300"], dev)["light"], 300)
        self.assertTrue(any("als 300" in line for line in dev.ran))
        self.assertEqual(self.run_json(["led"], dev)["led"], [255, 96, 0])
        self.assertTrue(self.run_json(["ui", "debug"], dev)["debug_ui"])

    def test_input_reports_what_it_did(self):
        q = mock.Mock()
        doc = self.run_json(["input", "tap", "10", "20"], FakeDevice({}), q)
        self.assertEqual((doc["command"], doc["point"], doc["hold_ms"]), ("input tap", [10, 20], 80))
        doc = self.run_json(["input", "press", "volume-up", "volume-down"], FakeDevice({}), q)
        self.assertEqual(doc["roles"], ["volume-up", "volume-down"])
        self.assertFalse(doc["power_cut"])
        q.key.assert_any_call("volumeup", True)

    def test_text_output_stays_as_it_was(self):
        dev = FakeDevice({"test_battery/capacity": "42\n", "emulator/led": "1 2 3\n"})
        with mock.patch.object(cli, "Instance", return_value=dev):
            self.assertEqual(call(["power", "battery"])[1], "42%\n")
            self.assertEqual(call(["led"])[1], "1 2 3\n")


if __name__ == "__main__":
    unittest.main()
