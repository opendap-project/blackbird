"""QEMU for a virtual device: the program, its firmware, its sound and LAN options, and the
machine arguments every start passes. The model's own arguments come from compose."""
import os
import pathlib
import shutil
import subprocess

def program():
    return shutil.which("qemu-system-aarch64") or "qemu-system-aarch64"


def accelerator(darwin):
    """The accelerator and the host's own audio backend."""
    return ("hvf", "coreaudio") if darwin else ("kvm", "pa")


def carries_sound_patches(qemu):
    """Whether this QEMU is odw qemu's build with OpenDAP's sound patches: its
    version line names the patch set, `QEMU emulator version 11.1.2 (opendap1)`."""
    try:
        r = subprocess.run([qemu, "--version"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False
    first = r.stdout.splitlines()[0] if r.stdout else ""
    return "(opendap" in first


def firmware(qemu):
    """QEMU's own UEFI firmware for aarch64, next to the binary that runs: <prefix>/share/qemu,
    whichever way QEMU was installed; then the distribution paths."""
    real = pathlib.Path(shutil.which(qemu) or qemu).resolve()
    for d in (real.parent.parent / "share/qemu", pathlib.Path("/usr/share/qemu"), pathlib.Path("/usr/share/AAVMF")):
        for name in ("edk2-aarch64-code.fd", "AAVMF_CODE.fd"):
            if (d / name).is_file():
                return d / name
    return real.parent.parent / "share/qemu/edk2-aarch64-code.fd"


def sound(dbus, direct, host_audio):
    """The sound follows the display: through D-Bus with it, to the host's audio without it.
    QEMU's audio timer pulls the input one block a tick; at its default 10 ms a loaded host
    stretches the ticks and the input falls behind real time (measured: 73 % of it, the
    guest's capture then fails), so it ticks every 5 ms: room to keep up (ADR 0003).
    With the QEMU odw qemu builds (its sound patches) both directions skip
    the mixing engine and carry every format bit for bit; a stock QEMU 11.1 needs the engine
    for the input, which paces it and doubles a mono capture (the window halves it)."""
    if not dbus:
        return host_audio
    return "dbus,out.mixing-engine=off," + ("in.mixing-engine=off" if direct else "in.fixed-settings=off") + ",timer-period=5000"


def lan_prefix(qemu, mac):
    """The LAN NIC through socket_vmnet when it runs (odw vmnet): QEMU is
    started by socket_vmnet_client, which passes the connection as fd 3. `qemu` is the command
    that runs QEMU (its launcher words, then the program); `mac` is the board's LAN address (its
[network] lan_mac), and without one there is no LAN NIC."""
    if os.environ.get("OPENDAP_EMULATOR_NET") == "user" or not mac:
        return list(qemu), None
    client = "/opt/socket_vmnet/bin/socket_vmnet_client"
    client = client if os.access(client, os.X_OK) else None
    socks = ([os.environ["OPENDAP_EMULATOR_LAN_SOCKET"]] if os.environ.get("OPENDAP_EMULATOR_LAN_SOCKET") else []) + \
        sorted(str(p) for p in pathlib.Path("/var/run").glob("socket_vmnet.bridged.*")) + ["/var/run/socket_vmnet"]
    sock = next((s for s in socks if pathlib.Path(s).is_socket()), None)
    if client and sock:
        return [client, sock, *qemu, "-netdev", "socket,id=lan,fd=3", "-device", f"virtio-net-pci,netdev=lan,mac={mac}"], sock
    return list(qemu), None


def machine(name, accel, fw, vars_fd, description, display, vnc_display, qmp, window_qmp, console_log):
    """The arguments of every start after the model's: identity, firmware, the description over
    fw_cfg, the display, the monitors and the serial console."""
    return ["-name", name, "-accel", accel,
            "-drive", f"if=pflash,format=raw,readonly=on,file={fw}",
            "-drive", f"if=pflash,format=raw,file={vars_fd}",
            "-fw_cfg", f"name=opt/cc.opendap/device-description,file={description}",
            *display, "-vnc", f"127.0.0.1:{vnc_display}",
            "-qmp", f"unix:{qmp},server=on,wait=off",
            # A monitor of its own for the simulator window, which keeps its connection open:
            # a QMP socket serves one client at a time, and the tools use the first.
            "-qmp", f"unix:{window_qmp},server=on,wait=off",
            "-serial", f"file:{console_log}"]
