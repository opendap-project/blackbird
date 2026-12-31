"""One running virtual device: its state folder, QEMU process, endpoints and management link.

State lives in $XDG_STATE_HOME/opendap/vdev/<model>/ (not in a repository): the disk on top of
the image, firmware variables, the composed description, QMP socket, console and QEMU logs.
"""
import json
import os
import pathlib
import platform
import re
import shutil
import signal
import subprocess
import sys
import time

from . import compose, macos, workspace
from .board import EMULATOR_RUN, TEST_POWER
from . import qemu as qemu_
from .qmp import Qmp

# The device's power service (RFC 0017 §3). An image from before the rename has odap-reboot on the
# PATH instead: tried second, for one minor release (HL-89 follow-up removes it).
POWER = 'p=/usr/lib/blackbird/power; [ -x "$p" ] || p=odap-reboot; "$p"'

SSH_OPTS = ["-o", "ConnectTimeout=5", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR"]


class InstanceError(Exception):
    pass


def env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        raise InstanceError(f"{name} must be a number")


class Instance:
    def __init__(self, model_name):
        self.model_name = model_name
        self.model = compose.load(compose.model_path(model_name))
        self.name = self.model["model"]["name"]
        self.state = workspace.state_dir(model_name)
        self.ssh_port = env_int("ODAP_SSH_PORT", 2222)
        self.vnc_display = env_int("ODAP_VNC_DISPLAY", 0)

    # Paths
    @property
    def pid_file(self): return self.state / "qemu.pid"
    @property
    def qmp_socket(self): return self.state / "qmp.sock"

    @property
    def window_qmp_socket(self): return self.state / "qmp-window.sock"
    @property
    def console_log(self): return self.state / "console.log"
    @property
    def qemu_log(self): return self.state / "qemu.log"
    @property
    def disk(self): return self.state / "disk.qcow2"

    def image(self):
        """The Blackbird OS disk image (rfcs 0009, os ADR 0014): ODAP_IMAGE; else the build output of a blackbird
        checkout's os/ (workspace.blackbird_dir), when there is one (a maintainer's latest build); else the user's
        images, where released images go. Users need no toolkit and no checkout."""
        if os.environ.get("ODAP_IMAGE"):
            return pathlib.Path(os.environ["ODAP_IMAGE"]).expanduser()
        try:
            built = workspace.blackbird_dir("os") / "image/mkosi.output"
        except workspace.NotFound:
            built = None
        return find_image(built, USER_IMAGES)

    def pid(self):
        try:
            pid = int(self.pid_file.read_text())
            os.kill(pid, 0)
            return pid
        except (OSError, ValueError):
            return None

    def status(self):
        pid = self.pid()
        try:
            image = str(self.image())
            image_present = pathlib.Path(image).is_file()
        except workspace.NotFound as e:
            image, image_present = str(e), False
        return {
            "schema": "blackbird.emulator-status/v1",
            "model": self.model["model"]["id"],
            "name": self.name,
            "state": "running" if pid else "stopped",
            "pid": pid,
            "endpoints": {
                "ssh": f"127.0.0.1:{self.ssh_port}",
                "vnc": f"127.0.0.1:{5900 + self.vnc_display}",
                "qmp": str(self.qmp_socket),
            },
            # building: a toolkit is rebuilding it (its <image>.building marker, rfcs 0009).
            "image": {"path": image, "present": image_present,
                      "building": pathlib.Path(image + ".building").exists()},
            "dev_key": str(workspace.dev_key()),
            "console_log": str(self.console_log),
            "qemu_log": str(self.qemu_log),
            "state_dir": str(self.state),
        }

    # Management link
    def ssh_argv(self, command=()):
        # One connection shared by every call (OpenSSH's multiplexing): a call opens a session on
        # it, with no new key exchange or login, and the connection stays a minute after the last.
        # The socket lives in ~/.ssh (only this user's: never a shared directory like /tmp, where
        # another user could plant one) and its path is kept short (Unix sockets allow about 104
        # bytes on macOS, and ssh adds a suffix); %C is a hash of this user, host and port, so
        # instances never share one.
        sockets = pathlib.Path.home() / ".ssh"
        sockets.mkdir(mode=0o700, exist_ok=True)
        mux = ["-o", "ControlMaster=auto", "-o", f"ControlPath={sockets}/odap-%C", "-o", "ControlPersist=60"]
        return ["ssh", "-i", str(workspace.dev_key()), "-p", str(self.ssh_port), *SSH_OPTS, *mux, "root@127.0.0.1", "--", *command]

    def ssh(self, *command, check=True, capture=True):
        """Run on the device. ssh joins its arguments into one line for the remote shell, so pass
        a command line as one string when it has redirections or operators."""
        r = subprocess.run(self.ssh_argv(command), capture_output=capture, text=True)
        if check and r.returncode != 0:
            raise InstanceError(f"on the device: {' '.join(command)}: {(r.stderr or '').strip() or r.returncode}")
        return r

    # Lifecycle
    def start(self, window=False, on_top=True, framed=True):
        if self.pid():
            raise InstanceError(f"{self.name} is already running (pid {self.pid()})")
        image = self.image()
        if not image.is_file():
            raise InstanceError(f"no image at {image}: build it with odw image build disk")
        self.state.mkdir(parents=True, exist_ok=True)
        # The disk is an overlay of one image: recreated when the image is another one. Its identity
        # is the image's path, size and modification time when the overlay was made; the overlay's
        # own time says nothing (it changes with every write while the device runs), and an overlay
        # applied to a different base corrupts the file system.
        base_file = self.state / "disk.base"
        st = image.stat()
        identity = f"{image}\n{st.st_size}\n{st.st_mtime_ns}"
        if not self.disk.exists() or (base_file.read_text() if base_file.exists() else "") != identity:
            self.disk.unlink(missing_ok=True)
            size = compose.storage_gb(self.model)
            subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", "raw", "-b", str(image), str(self.disk), f"{size}G"], check=True)
            base_file.write_text(identity)
        vars_fd = self.state / "vars.fd"
        if not vars_fd.exists():
            vars_fd.write_bytes(b"\0" * (64 << 20))
        description = self.state / "description.toml"
        description.write_text(compose.description(self.model))

        darwin = platform.system() == "Darwin"
        accel, audio = qemu_.accelerator(darwin)
        qemu = qemu_.program()
        fw = qemu_.firmware(qemu)
        # The display over D-Bus, peer to peer (ADR 0002): the simulator window attaches to it
        # through its QMP socket and receives each frame as the guest draws it. Without a client it
        # costs nothing. VNC stays for other clients.
        display = ["-display", "dbus,p2p=yes,audiodev=snd0"]
        launcher = []
        # The window is the simulator window (viewer/, ADR 0001); QEMU's own window
        # (ODAP_WINDOW=qemu) is the fallback, without the frame and the sidebar.
        viewer = window and os.environ.get("ODAP_WINDOW") != "qemu" and build_viewer()
        if window and not viewer:
            zoom = "on" if os.environ.get("ODAP_WINDOW_ZOOM") == "fit" else "off"
            if darwin:
                display = ["-display", f"cocoa,zoom-to-fit={zoom}"]
                qemu = self._app_bundle(qemu)
                if on_top:
                    lib = macos.window_on_top_library()
                    if lib:
                        # Only QEMU loads it: env sets the variable for the program it runs.
                        launcher = ["/usr/bin/env", f"DYLD_INSERT_LIBRARIES={lib}"]
            else:
                display = ["-display", f"gtk,zoom-to-fit={zoom}"]

        argv, lan = qemu_.lan_prefix(launcher + [qemu], compose.network(self.model).get("lan_mac"))
        dbus = display[1].startswith("dbus")
        direct = qemu_.carries_sound_patches(qemu)
        (self.state / "sound-input").write_text("direct\n" if direct and dbus else "mixing-engine\n")
        argv += compose.qemu_args(self.model, {"run.disk": str(self.disk), "run.ssh_port": self.ssh_port, "host.audio": audio,
                                               "run.sound": qemu_.sound(dbus, direct, audio)})
        argv += qemu_.machine(self.name, accel, fw, vars_fd, description, display, self.vnc_display,
                              self.qmp_socket, self.window_qmp_socket, self.console_log)
        # Not -daemonize: on macOS it forks after CoreAudio initializes and crashes.
        with open(self.qemu_log, "w") as log:
            p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        self.pid_file.write_text(str(p.pid))
        time.sleep(1)
        if p.poll() is not None:
            raise InstanceError(f"QEMU exited: {self.qemu_log.read_text().strip()}")
        if viewer:
            self.open_window(viewer, on_top=on_top, framed=framed)
        return lan

    def open_window(self, viewer=None, on_top=True, framed=True):
        """The simulator window for this running instance: its display over D-Bus (ADR 0002),
        framed by the device, with the sidebar. It closes when the instance stops."""
        viewer = viewer or build_viewer()
        if not viewer:
            raise InstanceError("the simulator window is not built (cargo, viewer/)")
        f = compose.frame(self.model)
        if f is None:
            framed = False
            d = compose.display(self.model)
            f = {"frame": None, "display": d, "controls": compose.controls(self.model)}
        frame = self.state / "frame.json"
        frame.write_text(json.dumps(f))
        program = self._app_bundle(viewer) if platform.system() == "Darwin" else viewer
        argv = [program, "--frame", str(frame),
                "--qmp", str(self.window_qmp_socket), "--checkout", str(ROOT), "--name", self.name]
        argv += [] if framed else ["--no-frame"]
        argv += [] if on_top else ["--no-on-top"]
        input_mode = self.state / "sound-input"
        argv += ["--input-direct"] if input_mode.exists() and input_mode.read_text().strip() == "direct" else []
        with open(self.state / "window.log", "w") as log:
            subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)

    def stop(self, timeout=30):
        """An orderly power-off over the management link; QEMU is stopped if the guest does not answer."""
        pid = self.pid()
        if pid:
            self.ssh("systemctl", "poweroff", check=False)
            for _ in range(timeout):
                if not self.pid():
                    break
                time.sleep(1)
            if self.pid():
                os.kill(pid, signal.SIGTERM)
        self.pid_file.unlink(missing_ok=True)

    def reboot(self, mode="normal"):
        """Restart into a boot mode, through the device's own power service (blackbird os)."""
        r = self.ssh(POWER, mode, check=False)
        if r.returncode == 2:
            err = (r.stderr or "").strip()
            raise ValueError(err.removeprefix("power: ").removeprefix("odap-reboot: ") or f"no mode {mode}")
        if r.returncode not in (0, 255):  # 255: the connection closed as the device went down
            raise InstanceError((r.stderr or "").strip() or "the reboot failed")

    def hardware(self):
        """The virtual hardware's physical state (`blackbird.emulator-hardware/v1`), not what the
        device's system makes of it: the card in the socket and the USB devices on the port
        (QEMU), the charger and the battery (the board's battery model, test_power)."""
        if not self.pid():
            raise InstanceError(f"{self.name} is not running (odap-vdev start)")
        q = Qmp(self.qmp_socket)
        sd = any(b.get("qdev") == "sd0" and "inserted" in b for b in q.cmd("query-block"))
        usb = re.findall(r"ID: (\S+)", q.cmd("human-monitor-command", **{"command-line": "info usb"}) or "")
        charger, battery, led, light, mic = False, None, None, None, None
        # One round trip: the battery model, then the faceplate (blackbird-emulator-bsp-hw), each line or "-".
        files = [f"{TEST_POWER}/usb_online", f"{TEST_POWER}/battery_capacity",
                 f"{EMULATOR_RUN}/led", f"{EMULATOR_RUN}/als", f"{EMULATOR_RUN}/mic"]
        r = self.ssh(f"for f in {' '.join(files)}; do (cat $f 2>/dev/null || echo -) | head -1; done", check=False)
        if r.returncode == 0:
            lines = [l.strip() for l in r.stdout.splitlines()] + ["-"] * 5
            charger = lines[0] in ("on", "1")
            battery = int(lines[1]) if lines[1].isdigit() else None
            rgb = lines[2].split()
            led = [int(v) for v in rgb] if len(rgb) == 3 and all(v.isdigit() for v in rgb) else None
            light = int(lines[3]) if lines[3].isdigit() else None
            mic = {"1": True, "0": False}.get(lines[4])
        # The status LED shows (r, g, b, 0–255); light is the lux the ambient light sensor sees.
        return {"schema": "blackbird.emulator-hardware/v1", "sd": sd, "usb": usb, "charger": charger, "battery": battery,
                "led": led, "light": light, "mic": mic}

    def boot_modes(self):
        return self.ssh(POWER, "--list").stdout.split()

    def wait_ssh(self, timeout=120):
        end = time.time() + timeout
        while time.time() < end:
            if self.ssh("true", check=False).returncode == 0:
                return True
            time.sleep(2)
        return False

    # Helpers
    def _app_bundle(self, program):
        return macos.app_bundle(self.state, self.name, self.model_name, program)

# Where a user's images are, without a toolkit or a blackbird checkout.
# The disk profile's output (os ADR 0014). An image built before the profile was renamed from qemu has the old
# name: tried second, for one minor release.
IMAGE_NAMES = ("blackbird-os-disk.raw", "blackbird-os-qemu.raw")


def find_image(built, user):
    """The image to boot: the checkout's build output (`built`, or None) first, even while it builds, then the
    user's images; each under its current name, then its name from before the rename. Neither: the user's
    disk image, so the error names where to put one."""
    for name in IMAGE_NAMES:
        if built and ((built / name).is_file() or (built / f"{name}.building").exists()):
            return built / name
    for name in IMAGE_NAMES:
        if (user / name).is_file():
            return user / name
    return user / IMAGE_NAMES[0]


USER_IMAGES = pathlib.Path(os.environ.get("XDG_DATA_HOME", pathlib.Path.home() / ".local/share")) / "opendap/images"


ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOL = ROOT / "bin/odap-vdev"


def build_viewer():
    """The simulator window (emulator/viewer, blackbird-emulator-viewer), built with cargo when its sources changed (cargo decides);
    None, with a note, if it cannot be built."""
    manifest = ROOT.parent / "Cargo.toml"
    if not shutil.which("cargo"):
        print("odap-vdev: no cargo: using QEMU's own window (install Rust for the simulator window)", file=sys.stderr)
        return None
    r = subprocess.run(["cargo", "build", "--release", "-q", "-p", "blackbird-emulator-viewer", "--manifest-path", str(manifest)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        print(f"odap-vdev: the simulator window did not build; using QEMU's own window:\n{r.stderr.strip()[-800:]}", file=sys.stderr)
        return None
    return str(ROOT.parent / "target/release/blackbird-emulator-viewer")


