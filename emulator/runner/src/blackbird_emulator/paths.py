"""Blackbird's own folders a virtual device needs (the OS image build), and the host-wide state and keys.

The emulator is a developer tool (`opendap emulator`): it reads no workspace list, no other repository and no
maintainer variable (BP-22, command standard §9). A folder of blackbird (os/, ui/) is the one in the checkout
that holds the emulator. Users need none: released images come from their own image folder (instance.image).
"""
import os
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
EMULATOR = HERE.parents[2]


class NotFound(Exception):
    pass


def blackbird_dir(folder):
    """The `folder` of blackbird (for example "os") in the checkout that holds the emulator. Raises NotFound
    with how to provide it."""
    top = next((d for d in [EMULATOR, *EMULATOR.parents] if (d / ".git").exists()), None)
    if top and (top / folder).is_dir():
        return top / folder
    raise NotFound(f"no {folder}/ folder of blackbird: run the emulator from a blackbird checkout")


def state_dir(model):
    base = pathlib.Path(os.environ.get("XDG_STATE_HOME", pathlib.Path.home() / ".local/state"))
    return base / "opendap" / "emulator" / model


def dev_key():
    """The user's SSH key for virtual devices: OPENDAP_DEV_KEY, else ~/.local/share/opendap/dev-ssh.
    Maintainers' images trust it (`opendap dev-key create` makes it); device pairing will add it to others."""
    if os.environ.get("OPENDAP_DEV_KEY"):
        return pathlib.Path(os.environ["OPENDAP_DEV_KEY"]).expanduser()
    base = pathlib.Path(os.environ.get("XDG_DATA_HOME", pathlib.Path.home() / ".local/share"))
    return base / "opendap" / "dev-ssh" / "id_ed25519"
