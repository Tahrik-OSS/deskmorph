"""Snapshots of the user's desktop so any look can be undone.

- original/: taken once, before the very first apply. Never overwritten.
- last/:     taken before every apply, used by the "Keep this look?" auto-revert.

A snapshot stores every dconf key/dir DeskMorph may change plus the
~/.config/gtk-4.0 override files.
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from . import paths, profiles
from .dconf import Dconf

GTK4_ENTRIES = ("gtk.css", "gtk-dark.css", "assets", "windows-assets")
COMPLETE = ".complete"


class SnapshotError(RuntimeError):
    pass


def has_original() -> bool:
    return (paths.original_snapshot_dir() / COMPLETE).is_file()


def snapshot(dest: Path, dconf: Dconf | None = None) -> None:
    """Write a complete snapshot to `dest` atomically (tmp dir + rename)."""
    dconf = dconf or Dconf()
    tmp = dest.with_name(dest.name + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)

    keys = {k: dconf.read(k) for k in profiles.managed_keys()}
    dirs = {d: dconf.dump(d) for d in profiles.MANAGED_DIRS}

    gtk4_src = paths.gtk4_config_dir()
    gtk4_present = []
    for entry in GTK4_ENTRIES:
        src = gtk4_src / entry
        if src.is_symlink() or src.exists():
            gtk4_present.append(entry)
            dst = tmp / "gtk-4.0" / entry
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_symlink():
                dst.symlink_to(src.readlink())
            elif src.is_dir():
                shutil.copytree(src, dst, symlinks=True)
            else:
                shutil.copy2(src, dst)

    meta = {
        "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "keys": keys,
        "dirs": dirs,
        "gtk4": gtk4_present,
    }
    (tmp / "snapshot.json").write_text(json.dumps(meta, indent=2))
    (tmp / COMPLETE).write_text(meta["created"] + "\n")

    if dest.exists():
        shutil.rmtree(dest)
    tmp.rename(dest)


def ensure_original(dconf: Dconf | None = None) -> bool:
    """Take the original snapshot if it does not exist yet. Returns True if taken.
    Write-once: an existing complete original snapshot is never touched."""
    if has_original():
        return False
    dest = paths.original_snapshot_dir()
    if dest.exists():  # incomplete leftover from a crash
        shutil.rmtree(dest)
    try:
        snapshot(dest, dconf)
    except Exception as exc:
        raise SnapshotError(f"Could not save your original layout: {exc}") from exc
    if not has_original():
        raise SnapshotError("Original layout snapshot is incomplete")
    return True


def load(src: Path) -> dict:
    if not (src / COMPLETE).is_file():
        raise SnapshotError(f"No complete snapshot in {src}")
    return json.loads((src / "snapshot.json").read_text())


def original_keys() -> dict[str, str | None]:
    return load(paths.original_snapshot_dir())["keys"] if has_original() else {}


def restore(src: Path, dconf: Dconf | None = None) -> None:
    dconf = dconf or Dconf()
    meta = load(src)

    # Extension settings first, then loose keys (enabled-extensions last so
    # extensions start with their restored settings).
    for d, dump in meta["dirs"].items():
        dconf.reset_dir(d)
        dconf.load(d, dump)
    # Folders DeskMorph started managing after this snapshot was taken held
    # nothing of the user's then, so clearing them restores that state.
    for d in profiles.MANAGED_DIRS:
        if d not in meta["dirs"]:
            dconf.reset_dir(d)

    keys = dict(meta["keys"])
    late = [k for k in keys if k.startswith("/org/gnome/shell/") and "extensions/" not in k]
    for k, v in keys.items():
        if k in late:
            continue
        _set(dconf, k, v)
    for k in late:
        _set(dconf, k, keys[k])

    restore_gtk4(src, meta.get("gtk4", []))


def _set(dconf: Dconf, key: str, value: str | None) -> None:
    if value is None:
        dconf.reset(key)
    else:
        dconf.write(key, value)


def clear_gtk4_override() -> None:
    cfg = paths.gtk4_config_dir()
    for entry in GTK4_ENTRIES:
        p = cfg / entry
        if p.is_symlink() or p.is_file():
            p.unlink()
        elif p.is_dir():
            shutil.rmtree(p)


def restore_gtk4(src: Path, present: list[str]) -> None:
    clear_gtk4_override()
    cfg = paths.gtk4_config_dir()
    for entry in present:
        s = src / "gtk-4.0" / entry
        d = cfg / entry
        d.parent.mkdir(parents=True, exist_ok=True)
        if s.is_symlink():
            d.symlink_to(s.readlink())
        elif s.is_dir():
            shutil.copytree(s, d, symlinks=True)
        else:
            shutil.copy2(s, d)
