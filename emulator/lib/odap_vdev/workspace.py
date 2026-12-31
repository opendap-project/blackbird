"""Blackbird's own folders a virtual device needs (the OS image build), and the host-wide state and keys.

The emulator is a developer tool: it reads no workspace list and no other repository (BP-22). A folder of
blackbird (os/, ui/) is the one in the checkout that holds the emulator, else under ODAP_BLACKBIRD_DIR. Users
need neither: released images come from their own image folder (instance.image).
"""
import os
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent


class NotFound(Exception):
    pass


def blackbird_dir(folder):
    """The `folder` of blackbird (for example "os"): in the checkout that holds the emulator, else under
    ODAP_BLACKBIRD_DIR. Raises NotFound with how to provide it."""
    top = next((d for d in [REPO, *REPO.parents] if (d / ".git").exists()), None)
    env = os.environ.get("ODAP_BLACKBIRD_DIR")
    for cand in (top and top / folder, env and pathlib.Path(env).expanduser() / folder):
        if cand and cand.is_dir():
            return cand
    raise NotFound(f"no {folder}/ folder of blackbird: run from a blackbird checkout, or set ODAP_BLACKBIRD_DIR")


def state_dir(model):
    base = pathlib.Path(os.environ.get("XDG_STATE_HOME", pathlib.Path.home() / ".local/state"))
    return base / "opendap" / "vdev" / model


def dev_key():
    """The user's SSH key for virtual devices: ODAP_DEV_KEY, else ~/.local/share/opendap/dev-ssh.
    Maintainers' images trust it (`opendap dev-key create` makes it); device pairing will add it to others."""
    if os.environ.get("ODAP_DEV_KEY"):
        return pathlib.Path(os.environ["ODAP_DEV_KEY"]).expanduser()
    base = pathlib.Path(os.environ.get("XDG_DATA_HOME", pathlib.Path.home() / ".local/share"))
    return base / "opendap" / "dev-ssh" / "id_ed25519"
