"""The simulator window on macOS: the app bundle named after the model, which gives the window a
name, an icon and no App Nap, and the library that keeps QEMU's own window on top."""
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys

from . import workspace


def app_bundle(state, name, model_name, program):
    """On macOS the window belongs to an app bundle named after the model."""
    app = state / f"{name}.app"
    (app / "Contents/MacOS").mkdir(parents=True, exist_ok=True)
    exe = pathlib.Path(program).name
    for old in (app / "Contents/MacOS").iterdir():
        old.unlink()
    link = app / "Contents/MacOS" / exe
    link.symlink_to(program)
    # The OpenDAP app icon from Blackbird UI's brand export, not QEMU's generic one; without the
    # export (no checkout, no ODAP_BLACKBIRD_DIR) the window keeps QEMU's.
    try:
        icon = workspace.blackbird_dir("ui") / "export/brand/opendap-app.icns"
    except workspace.NotFound:
        icon = None
    if icon and icon.is_file():
        (app / "Contents/Resources").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(icon, app / "Contents/Resources/AppIcon.icns")
    # No App Nap: the window answers QEMU's sound synchronously (ADR 0003), and a napping
    # window, behind others on a loaded host, went seconds without running; QEMU then waited
    # and the guest's playback and capture failed together.
    (app / "Contents/Info.plist").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleIdentifier</key><string>cc.opendap.emulator.{model_name}</string>
  <key>CFBundleName</key><string>{name}</string>
  <key>CFBundleExecutable</key><string>{exe}</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>LSAppNapIsDisabled</key><true/>
</dict></plist>
""")
    # Tell Launch Services the bundle changed, so the Dock shows the current icon.
    os.utime(app, None)
    return str(link)


def window_on_top_library():
    """The library that keeps QEMU's window on top (host/macos/window-on-top.m), built with the
    system's clang once per source and kept in the cache; None, with a note, if it cannot be."""
    src = pathlib.Path(__file__).resolve().parents[2] / "host/macos/window-on-top.m"
    digest = hashlib.sha256(src.read_bytes()).hexdigest()[:16]
    out = pathlib.Path(os.environ.get("XDG_CACHE_HOME", pathlib.Path.home() / ".cache")) / f"opendap/vdev/window-on-top-{digest}.dylib"
    if out.is_file():
        return str(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["clang", "-dynamiclib", "-fobjc-arc", "-framework", "AppKit", "-O2", "-o", str(out), str(src)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(f"odap-vdev: the window cannot stay on top (clang: {r.stderr.strip() or r.returncode}); "
              "install the Xcode command-line tools", file=sys.stderr)
        return None
    return str(out)
