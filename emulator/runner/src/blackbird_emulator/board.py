"""The virtual board's interfaces inside the guest, as the runner reaches them over the management
link: the battery model's parameters (test_power), the faceplate adapter's run directory
(blackbird-emulator-bsp-hw) and the settings tool, and the ranges every setter accepts, from the
hardware schema (blackbird.emulator-hardware/v1). The board support package states the same paths
for its own side, and tests keep the two in step."""
import json
import pathlib

# The battery model's parameters (the kernel's test_power module).
TEST_POWER = "/sys/module/test_power/parameters"
# The faceplate adapter's state files and command FIFO.
EMULATOR_RUN = "/run/blackbird/emulator"
# The board's settings, kept across reboots (emulator-settings).
SETTINGS_TOOL = "/usr/lib/blackbird/emulator-settings"

HARDWARE_SCHEMA = pathlib.Path(__file__).resolve().parents[4] / "schemas/emulator-hardware.schema.json"


def _ranges():
    props = json.loads(HARDWARE_SCHEMA.read_text())["properties"]
    return {k: (props[k]["minimum"], props[k]["maximum"]) for k in ("battery", "light")}


# What a setter accepts, inclusive: battery in percent, light in lux.
RANGES = _ranges()
