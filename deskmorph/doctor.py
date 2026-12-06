"""`deskmorph doctor`: environment and installation health report."""

from __future__ import annotations

import os
import shutil

from . import VERSION, applier, assets, backup, keybinding, paths, profiles
from .dconf import Dconf
from .extensions import COMPANION, USER_THEME, ShellExtensions, shell_version

OK, WARN, FAIL = "ok", "warn", "fail"


def run() -> list[tuple[str, str, str]]:
    """Return (status, check, detail) rows."""
    rows: list[tuple[str, str, str]] = []
    def add(status: str, check: str, detail: str = "") -> None:
        rows.append((status, check, detail))

    add(OK, "DeskMorph", VERSION)
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "")
    add(OK if "GNOME" in desktop else FAIL, "Desktop", desktop or "unknown")
    add(OK, "Session", os.environ.get("XDG_SESSION_TYPE", "unknown"))
    add(OK, "Packaging",
        "Flatpak" if os.environ.get("FLATPAK_ID") else "native")

    dconf_ok = shutil.which("dconf") is not None
    add(OK if dconf_ok else FAIL, "dconf tool", shutil.which("dconf") or "missing")
    ext = ShellExtensions(Dconf()) if dconf_ok else None
    version = shell_version(ext)
    add(OK if ext and ext.available else WARN, "Shell extensions D-Bus",
        "available" if ext and ext.available else "unavailable: extensions need a logout")
    try:
        lf = applier.layout_file("cupertino", version)
        exact = lf.parent.name == version.split(".")[0]
        add(OK if exact else WARN, "GNOME Shell", f"{version} (layouts for {lf.parent.name})")
    except Exception as exc:
        add(FAIL, "GNOME Shell", f"{version}: {exc}")


    from . import sysdeps

    gmenu = sysdeps.gmenu_installed()
    add(OK if gmenu else WARN, "Start menu library (GMenu)",
        "installed" if gmenu else "missing: installed automatically when a look with a "
        "start menu is applied (or: sudo apt install gir1.2-gmenu-3.0)")
    add(OK if backup.has_original() else WARN, "Original layout snapshot",
        (str(paths.original_snapshot_dir()) if backup.has_original()
         else "not taken yet (first apply will take it)"))
    if dconf_ok:
        add(OK if keybinding.is_installed() else WARN, "Panic shortcut Super+Shift+R",
            "installed" if keybinding.is_installed() else "not installed yet")

    try:
        manifest = assets.load_manifest()
    except Exception as exc:
        add(FAIL, "Asset manifest", str(exc))
        return rows
    for p in profiles.PROFILES:
        missing = [a for a in p.assets if not assets.is_installed(manifest[a])]
        uncached = [a for a in p.assets if not assets.is_cached(manifest[a])]
        if not missing:
            add(OK, f"Look {p.label}", "assets installed")
        elif not uncached:
            add(OK, f"Look {p.label}", "downloaded, installs on first apply")
        else:
            add(WARN, f"Look {p.label}", "needs download: " + ", ".join(uncached))

    if ext:
        installed = ext.list()
        needed = sorted({u for p in profiles.PROFILES for u in p.extensions} | {USER_THEME})
        for uuid in needed:
            info = installed.get(uuid)
            if not info:
                add(WARN, f"Extension {uuid}", "not installed (installs on first use)")
            elif info.has_error or info.state == 3:
                add(FAIL, f"Extension {uuid}", "; ".join(ext.errors(uuid)) or "error")
            elif info.state == 4:
                add(FAIL, f"Extension {uuid}", "out of date for this GNOME version")
            else:
                add(OK, f"Extension {uuid}", "enabled" if info.enabled else "installed")
        add(OK if COMPANION in installed else WARN, "Top bar quick switch",
            "installed" if COMPANION in installed else "not installed")

    cur = applier.current()
    add(OK, "Current look", f"{cur['profile']} ({cur['variant']})" if cur else "your original")
    return rows


def print_report() -> int:
    rows = run()
    sym = {OK: "✔", WARN: "!", FAIL: "✘"}
    for status, check, detail in rows:
        print(f" {sym[status]} {check:<52} {detail}")
    return 1 if any(s == FAIL for s, _, _ in rows) else 0
