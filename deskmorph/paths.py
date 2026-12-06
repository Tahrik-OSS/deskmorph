"""Filesystem locations used by DeskMorph.

Everything is per-user so no root access is needed, and the same layout works
inside a Flatpak sandbox (given the filesystem permissions in the manifest).
"""

from __future__ import annotations

import os
from pathlib import Path


def _xdg(var: str, default: str) -> Path:
    value = os.environ.get(var)
    return Path(value) if value else Path.home() / default


def home() -> Path:
    return Path.home()


def data_home() -> Path:
    # Inside Flatpak XDG_DATA_HOME points into the sandbox; the host dirs we
    # need are exposed at their real paths, so always use ~/.local/share.
    if os.environ.get("FLATPAK_ID"):
        return Path.home() / ".local" / "share"
    return _xdg("XDG_DATA_HOME", ".local/share")


def config_home() -> Path:
    if os.environ.get("FLATPAK_ID"):
        return Path.home() / ".config"
    return _xdg("XDG_CONFIG_HOME", ".config")


def cache_dir() -> Path:
    return _xdg("XDG_CACHE_HOME", ".cache") / "deskmorph"


def state_dir() -> Path:
    """DeskMorph's own state: snapshots, installed-asset markers."""
    override = os.environ.get("DESKMORPH_STATE_DIR")
    return Path(override) if override else data_home() / "deskmorph"


def original_snapshot_dir() -> Path:
    return state_dir() / "original"


def last_snapshot_dir() -> Path:
    return state_dir() / "last"


def themes_dir() -> Path:
    return data_home() / "themes"


def icons_dir() -> Path:
    return data_home() / "icons"


def sounds_dir() -> Path:
    return data_home() / "sounds"


def fonts_dir() -> Path:
    return data_home() / "fonts"


def backgrounds_dir() -> Path:
    return data_home() / "backgrounds" / "deskmorph"


def extensions_dir() -> Path:
    return data_home() / "gnome-shell" / "extensions"


def gtk4_config_dir() -> Path:
    return config_home() / "gtk-4.0"


def app_data_dir() -> Path:
    """Read-only data shipped with the app (layouts, own themes, previews)."""
    override = os.environ.get("DESKMORPH_DATA")
    candidates = [
        Path(override) if override else None,
        Path(__file__).resolve().parent.parent / "data",  # source checkout
        Path("/app/share/deskmorph/data"),                # Flatpak
        Path("/usr/share/deskmorph/data"),                # .deb
    ]
    for c in candidates:
        if c and (c / "manifest.json").is_file():
            return c
    raise FileNotFoundError("DeskMorph data directory not found")
