"""Super+Shift+R panic shortcut that restores the original layout.

Registered as a GNOME custom keybinding. It lives outside the keys DeskMorph
snapshots, so it survives every look switch and every restore.
"""

from __future__ import annotations

import os
import shutil
import sys

from .dconf import Dconf, gv_str, gv_strv, parse_strv

LIST_KEY = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings"
PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/deskmorph-restore/"
BINDING = "<Shift><Super>r"


def restore_command() -> str:
    flatpak_id = os.environ.get("FLATPAK_ID")
    if flatpak_id:
        return f"flatpak run {flatpak_id} restore"
    exe = shutil.which("deskmorph")
    if exe:
        return f"{exe} restore"
    # Source checkout: run the package with the current interpreter.
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return f"env PYTHONPATH={root} {sys.executable} -m deskmorph restore"


def ensure(dconf: Dconf | None = None) -> None:
    dconf = dconf or Dconf()
    paths = parse_strv(dconf.read(LIST_KEY))
    if PATH not in paths:
        dconf.write(LIST_KEY, gv_strv([*paths, PATH]))
    dconf.write(PATH + "name", gv_str("DeskMorph: restore original layout"))
    dconf.write(PATH + "command", gv_str(restore_command()))
    dconf.write(PATH + "binding", gv_str(BINDING))


def remove(dconf: Dconf | None = None) -> None:
    dconf = dconf or Dconf()
    paths = parse_strv(dconf.read(LIST_KEY))
    if PATH in paths:
        dconf.write(LIST_KEY, gv_strv([p for p in paths if p != PATH]))
    dconf.reset_dir(PATH)


def is_installed(dconf: Dconf | None = None) -> bool:
    dconf = dconf or Dconf()
    return PATH in parse_strv(dconf.read(LIST_KEY))
