"""System libraries some looks need, installed on demand.

ArcMenu (start menus) and apps-menu (GNOME 2 Applications menu) import the
GMenu typelib inside GNOME Shell. It is a system package, so it is installed
through PackageKit, which shows GNOME's own password dialog. This works from a
.deb, a per-user install and a Flatpak (D-Bus name org.freedesktop.PackageKit).
If PackageKit is unavailable, `pkexec apt-get` is used instead.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Callable

Progress = Callable[[str], None]

GMENU_PACKAGE = "gir1.2-gmenu-3.0"
GMENU_EXTENSIONS = (
    "arcmenu@arcmenu.com",
    "apps-menu@gnome-shell-extensions.gcampax.github.com",
    "deskmorph-menu@deskmorph.github.io",
)
# Desktop Icons NG makes thumbnails with GnomeDesktop 3.
GNOME_DESKTOP_PACKAGE = "gir1.2-gnomedesktop-3.0"
GNOME_DESKTOP_EXTENSIONS = ("ding@rastersoft.com",)
_TYPELIB_DIRS = (
    "usr/lib/x86_64-linux-gnu/girepository-1.0",
    "usr/lib/aarch64-linux-gnu/girepository-1.0",
    "usr/lib/i386-linux-gnu/girepository-1.0",
    "usr/lib/girepository-1.0",
    "usr/lib64/girepository-1.0",
)

PK_NAME = "org.freedesktop.PackageKit"
PK_PATH = "/org/freedesktop/PackageKit"
PK_TX = "org.freedesktop.PackageKit.Transaction"
PK_FILTER_NOT_INSTALLED = 1 << 3  # PK_FILTER_ENUM_NOT_INSTALLED
PK_EXIT_SUCCESS = 1


class SysDepError(RuntimeError):
    pass


def host_roots() -> list[Path]:
    """Roots to search for host files. Inside a Flatpak the host's /usr is visible
    under /run/host (if shared)."""
    roots = [Path("/")]
    if os.path.exists("/.flatpak-info"):
        roots.insert(0, Path("/run/host"))
    return roots


def typelib_installed(name: str) -> bool:
    return any((root / d / name).is_file() for root in host_roots() for d in _TYPELIB_DIRS)


def gmenu_installed() -> bool:
    return typelib_installed("GMenu-3.0.typelib")


def gnome_desktop_installed() -> bool:
    return typelib_installed("GnomeDesktop-3.0.typelib")


def missing_packages(extensions: list[str]) -> list[str]:
    """System packages the given extensions need that are not installed."""
    missing = []
    if needs_gmenu(extensions) and not gmenu_installed():
        missing.append(GMENU_PACKAGE)
    if any(u in GNOME_DESKTOP_EXTENSIONS for u in extensions) and not gnome_desktop_installed():
        missing.append(GNOME_DESKTOP_PACKAGE)
    return missing


def needs_gmenu(extensions: list[str]) -> bool:
    return any(u in GMENU_EXTENSIONS for u in extensions)


# ------------------------------------------------------------- PackageKit

def _pk_transaction(bus, Gio, GLib, method: str, args, timeout_s: int = 900):
    """Run one PackageKit transaction; return the Package ids it reported."""
    tid = bus.call_sync(PK_NAME, PK_PATH, PK_NAME, "CreateTransaction", None,
                        GLib.VariantType("(o)"), 0, 10000, None).unpack()[0]
    ctx = GLib.MainContext.get_thread_default()
    loop = GLib.MainLoop.new(ctx, False)
    # Without this hint PackageKit checks authorization non-interactively and
    # refuses at once instead of showing GNOME's password dialog.
    bus.call_sync(PK_NAME, tid, PK_TX, "SetHints",
                  GLib.Variant("(as)", (["interactive=true",
                                         f"locale={os.environ.get('LANG', 'C')}"],)),
                  None, 0, 10000, None)
    state = {"ids": [], "exit": None, "error": None}

    def on_signal(_conn, _sender, _path, _iface, signal, params):
        if signal == "Package":
            state["ids"].append(params.unpack()[1])
        elif signal == "ErrorCode":
            state["error"] = params.unpack()[1]
        elif signal == "Finished":
            state["exit"] = params.unpack()[0]
            loop.quit()

    sub = bus.signal_subscribe(PK_NAME, PK_TX, None, tid, None,
                               Gio.DBusSignalFlags.NONE, on_signal)
    timer = GLib.timeout_source_new_seconds(timeout_s)
    timer.set_callback(lambda *_: loop.quit())
    timer.attach(ctx)
    try:
        bus.call_sync(PK_NAME, tid, PK_TX, method, args, None, 0, 10000, None)
        loop.run()
    finally:
        bus.signal_unsubscribe(sub)
        timer.destroy()
    if state["exit"] != PK_EXIT_SUCCESS:
        raise SysDepError(state["error"] or ("timed out" if state["exit"] is None
                                             else "the installation was cancelled"))
    return state["ids"]


def _install_packagekit(names: list[str]) -> None:
    from gi.repository import Gio, GLib

    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    # Runs on a worker thread: give it its own main context for the signals.
    ctx = GLib.MainContext.new()
    ctx.push_thread_default()
    try:
        ids = _pk_transaction(bus, Gio, GLib, "Resolve",
                              GLib.Variant("(tas)", (PK_FILTER_NOT_INSTALLED, names)))
        if not ids:
            return  # already installed
        _pk_transaction(bus, Gio, GLib, "InstallPackages",
                        GLib.Variant("(tas)", (0, ids)))
    finally:
        ctx.pop_thread_default()


def _install_pkexec(names: list[str]) -> None:
    if not (shutil.which("pkexec") and shutil.which("apt-get")):
        raise SysDepError("neither PackageKit nor pkexec/apt-get is available")
    proc = subprocess.run(["pkexec", "apt-get", "install", "-y", *names],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL,
                          check=False)
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout).strip().splitlines()
        raise SysDepError(msg[-1] if msg else f"pkexec exited with {proc.returncode}")


def _service_missing(exc: Exception) -> bool:
    text = str(exc)
    return any(k in text for k in ("ServiceUnknown", "NameHasNoOwner", "not provided by any .service"))


def install(names: list[str], progress: Progress | None = None) -> None:
    """Install system packages, asking for the admin password via polkit."""
    if progress:
        progress(f"Installing {', '.join(names)} (enter your password in the dialog)…")
    try:
        _install_packagekit(names)
        return
    except SysDepError:
        raise  # PackageKit answered: the user cancelled or the install failed
    except Exception as exc:
        # Only use pkexec when PackageKit is not installed at all. Any other
        # failure may come after the password dialog, and pkexec would ask again.
        if not _service_missing(exc):
            raise SysDepError(str(exc)) from exc
        pk_error = exc
    try:
        _install_pkexec(names)
    except SysDepError as exc:
        raise SysDepError(f"PackageKit: {pk_error}; pkexec: {exc}") from exc
