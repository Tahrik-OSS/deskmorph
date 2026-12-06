"""GNOME Shell extension handling through the Shell's own D-Bus API.

Installing goes through org.gnome.Shell.Extensions.InstallRemoteExtension, so
no root is needed and it works from a Flatpak sandbox. GNOME Shell shows its
own confirmation dialog and loads the extension immediately (no logout).
If that API is unavailable, extensions are downloaded from
extensions.gnome.org and unpacked into ~/.local/share/gnome-shell/extensions;
those need one logout on Wayland before they load.
"""

from __future__ import annotations

import io
import json
import shutil
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import paths
from .dconf import Dconf, gv_strv, parse_strv

Progress = Callable[[str], None]
BUS_NAME = "org.gnome.Shell.Extensions"
OBJ_PATH = "/org/gnome/Shell/Extensions"
EGO = "https://extensions.gnome.org"

# Extensions that define the desktop layout. When switching looks, every one
# of these that the target look does not use gets disabled so layouts never mix.
LAYOUT_EXTENSIONS = [
    "dash-to-dock@micxgx.gmail.com",
    "dash-to-panel@jderose9.github.com",
    "arcmenu@arcmenu.com",
    "blur-my-shell@aunetx",
    "apps-menu@gnome-shell-extensions.gcampax.github.com",
    "places-menu@gnome-shell-extensions.gcampax.github.com",
    "window-list@gnome-shell-extensions.gcampax.github.com",
    "globalmenu@ShiroOSL.github.io",
    "just-perfection-desktop@just-perfection",
    "ubuntu-dock@ubuntu.com",
    "ding@rastersoft.com",
    "deskmorph-menu@deskmorph.github.io",
]
USER_THEME = "user-theme@gnome-shell-extensions.gcampax.github.com"
COMPANION = "deskmorph@deskmorph.github.io"

# ExtensionState values from GNOME Shell (js/misc/extensionUtils.js)
STATE_NAMES = {1: "active", 2: "inactive", 3: "error", 4: "out of date",
               5: "downloading", 6: "initialized", 7: "deactivating",
               8: "activating", 99: "uninstalled"}


class ExtensionError(RuntimeError):
    pass


@dataclass
class ExtInfo:
    uuid: str
    state: int
    enabled: bool
    has_error: bool
    user: bool


class ShellExtensions:
    """Wrapper around the Shell D-Bus interface (None-safe if Shell is absent)."""

    def __init__(self, dconf: Dconf | None = None):
        self.dconf = dconf or Dconf()
        self._proxy = None
        try:
            from gi.repository import Gio

            self._Gio = Gio
            self._proxy = Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, None,
                BUS_NAME, OBJ_PATH, BUS_NAME, None,
            )
            if self._proxy.get_name_owner() is None:
                self._proxy = None
        except Exception:
            self._proxy = None
        self.needs_logout = False

    @property
    def available(self) -> bool:
        return self._proxy is not None

    def shell_version(self) -> str | None:
        if not self._proxy:
            return None
        v = self._proxy.get_cached_property("ShellVersion")
        return v.unpack() if v else None

    def list(self) -> dict[str, ExtInfo]:
        if not self._proxy:
            return self._list_from_disk()
        result = self._proxy.call_sync("ListExtensions", None, 0, 10000, None).unpack()[0]
        out = {}
        for uuid, info in result.items():
            out[uuid] = ExtInfo(
                uuid=uuid,
                state=int(info.get("state", 0)),
                enabled=bool(info.get("enabled", False)),
                has_error=bool(info.get("error")),
                user=int(info.get("type", 2)) == 2,
            )
        return out

    def _list_from_disk(self) -> dict[str, ExtInfo]:
        out = {}
        enabled = set(self.enabled())
        for root, user in ((paths.extensions_dir(), True),
                           (Path("/usr/share/gnome-shell/extensions"), False)):
            if root.is_dir():
                for d in root.iterdir():
                    out.setdefault(d.name, ExtInfo(d.name, 0, d.name in enabled, False, user))
        return out

    def is_installed(self, uuid: str) -> bool:
        return uuid in self.list()

    # ------------------------------------------------------------ install

    def install(self, uuid: str, progress: Progress | None = None) -> None:
        if progress:
            progress(f"Installing Shell extension {uuid.split('@')[0]}… (confirm in GNOME dialog)")
        if self._proxy:
            from gi.repository import GLib

            try:
                res = self._proxy.call_sync(
                    "InstallRemoteExtension", GLib.Variant("(s)", (uuid,)),
                    0, 300000, None,  # user has 5 minutes to answer the dialog
                ).unpack()[0]
            except Exception as exc:
                if "Timeout was reached" in str(exc):
                    raise ExtensionError(
                        f"nobody answered GNOME's dialog to install {uuid} in time") from exc
                raise ExtensionError(f"Installing {uuid} failed: {exc}") from exc
            if res == "cancelled":
                raise ExtensionError(f"Installation of {uuid} was cancelled")
            if res != "successful":
                raise ExtensionError(f"Installing {uuid} returned '{res}'")
            return
        self._install_from_ego(uuid)
        self.needs_logout = True

    def _install_from_ego(self, uuid: str) -> None:
        version = self.shell_version() or _gnome_shell_version_cli() or "48"
        major = version.split(".")[0]
        q = urllib.parse.urlencode({"uuid": uuid, "shell_version": major})
        req = urllib.request.Request(f"{EGO}/extension-info/?{q}",
                                     headers={"User-Agent": "DeskMorph"})
        with urllib.request.urlopen(req, timeout=30) as r:
            info = json.load(r)
        url = EGO + info["download_url"]
        req = urllib.request.Request(url, headers={"User-Agent": "DeskMorph"})
        with urllib.request.urlopen(req, timeout=60) as r:
            blob = r.read()
        dest = paths.extensions_dir() / uuid
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for name in z.namelist():
                if name.startswith("/") or ".." in name.split("/"):
                    raise ExtensionError(f"unsafe path in {uuid} zip: {name}")
            z.extractall(dest)

    def ensure_installed(self, uuids: list[str], progress: Progress | None = None) -> None:
        installed = self.list()
        for uuid in uuids:
            if uuid not in installed:
                self.install(uuid, progress)

    # ------------------------------------------------------------ enable

    def enabled(self) -> list[str]:
        return parse_strv(self.dconf.read("/org/gnome/shell/enabled-extensions"))

    def set_enabled_set(self, wanted: list[str], managed: list[str]) -> None:
        """Enable `wanted`; disable every managed extension not in `wanted`.
        Extensions the user enabled that we do not manage are left alone."""
        current = self.enabled()
        keep = [u for u in current if u not in managed or u in wanted]
        for u in wanted:
            if u not in keep:
                keep.append(u)
        self.dconf.write("/org/gnome/shell/enabled-extensions", gv_strv(keep))
        disabled = parse_strv(self.dconf.read("/org/gnome/shell/disabled-extensions"))
        new_disabled = [u for u in disabled if u not in wanted]
        if new_disabled != disabled:
            self.dconf.write("/org/gnome/shell/disabled-extensions", gv_strv(new_disabled))
        if self.dconf.read("/org/gnome/shell/disable-user-extensions") == "true":
            self.dconf.write("/org/gnome/shell/disable-user-extensions", "false")

    def retry(self, uuid: str) -> None:
        """Ask the Shell to load an extension again (after a failed load)."""
        if not self._proxy:
            return
        from gi.repository import GLib

        for method in ("DisableExtension", "EnableExtension"):
            try:
                self._proxy.call_sync(method, GLib.Variant("(s)", (uuid,)), 0, 10000, None)
            except Exception:
                pass

    def load_failed(self, uuid: str) -> bool:
        info = self.list().get(uuid)
        return bool(info and (info.state == 3 or info.has_error))

    def errors(self, uuid: str) -> list[str]:
        if not self._proxy:
            return []
        from gi.repository import GLib

        try:
            return list(self._proxy.call_sync(
                "GetExtensionErrors", GLib.Variant("(s)", (uuid,)), 0, 5000, None
            ).unpack()[0])
        except Exception:
            return []


def _gnome_shell_version_cli() -> str | None:
    import subprocess

    exe = shutil.which("gnome-shell")
    if not exe:
        return None
    out = subprocess.run([exe, "--version"], capture_output=True, text=True, check=False).stdout
    parts = out.strip().split()
    return parts[-1] if parts else None


def shell_version(ext: ShellExtensions | None = None) -> str:
    v = None
    if ext is not None:
        v = ext.shell_version()
    return v or _gnome_shell_version_cli() or "48"
