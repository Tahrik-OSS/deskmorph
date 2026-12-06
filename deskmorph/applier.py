"""Apply a look: assets, extensions, layout, settings, libadwaita override."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import assets, backup, keybinding, paths, profiles, sysdeps
from .dconf import Dconf
from .extensions import (
    COMPANION,
    LAYOUT_EXTENSIONS,
    USER_THEME,
    ExtensionError,
    ShellExtensions,
    shell_version,
)

Progress = Callable[[str], None]


@dataclass
class Result:
    profile: str
    variant: str
    needs_logout: bool = False
    warnings: list[str] = field(default_factory=list)


ARCMENU = "arcmenu@arcmenu.com"
DASH_TO_PANEL = "dash-to-panel@jderose9.github.com"
GMENU_HINT = ("The start menu needs the system library gir1.2-gmenu-3.0, which could not "
              "be installed. Apply this look again to retry. Until then the taskbar uses "
              "the Apps button as its start button.")
GMENU_LOGOUT_HINT = ("The start menu library was installed, but GNOME Shell has to load it "
                     "once more. Log out and back in to get the start menu. Until then the "
                     "taskbar uses the Apps button as its start button.")


def _terminal() -> str:
    for exe in ("kgx", "gnome-terminal", "ptyxis", "x-terminal-emulator", "xterm"):
        if shutil.which(exe):
            return exe
    return "gnome-terminal"


def _subs() -> dict[str, str]:
    return {
        "{backgrounds}": str(paths.backgrounds_dir()),
        "{state}": str(paths.state_dir()),
        "{icons}": str(paths.icons_dir()),
        "{themes}": str(paths.themes_dir()),
        "{terminal}": _terminal(),
    }


def show_apps_button_as_start(dconf: Dconf) -> None:
    """Make Dash to Panel's own Apps button the start button (first, visible).
    Used when ArcMenu cannot load, so the taskbar always has an app menu."""
    key = "/org/gnome/shell/extensions/dash-to-panel/panel-element-positions"
    raw = dconf.read(key)
    if not raw:
        return
    import ast

    data = json.loads(ast.literal_eval(raw))
    for elements in data.values():
        btn = next((e for e in elements if e["element"] == "showAppsButton"), None)
        if btn is None:
            continue
        btn["visible"] = True
        # sit right before the taskbar, sharing its position (left or centred)
        elements.remove(btn)
        task_i = next(i for i, e in enumerate(elements) if e["element"] == "taskbar")
        btn["position"] = elements[task_i]["position"]
        elements.insert(task_i, btn)
    from .dconf import gv_str

    dconf.write(key, gv_str(json.dumps(data, separators=(",", ":"))))


def substitute(text: str) -> str:
    for k, v in _subs().items():
        text = text.replace(k, v)
    return text


def layout_file(layout: str, version: str, data_dir: Path | None = None) -> Path:
    """Pick data/dconf/<major>/<layout>.ini for the running GNOME version,
    falling back to the closest older one, then the closest newer one."""
    data_dir = data_dir or paths.app_data_dir()
    root = data_dir / "dconf"
    try:
        major = int(version.split(".")[0])
    except ValueError:
        major = 48
    available = sorted(int(p.name) for p in root.iterdir() if p.name.isdigit()
                       and (p / f"{layout}.ini").is_file())
    if not available:
        raise FileNotFoundError(f"No layout file for {layout}")
    older = [v for v in available if v <= major]
    pick = older[-1] if older else available[0]
    return root / str(pick) / f"{layout}.ini"


def split_ini_by_dir(text: str) -> dict[str, str]:
    """Split a layout ini whose sections are extension names (e.g. [dash-to-panel])
    into per-directory dumps loadable with `dconf load <dir>`."""
    from .dconf import format_dump, parse_dump

    out: dict[str, str] = {}
    for section, items in parse_dump(text).items():
        ext, _, sub = section.partition("/")
        path = f"/org/gnome/shell/extensions/{ext}/"
        out.setdefault(path, "")
        out[path] += format_dump({sub or "/": items})
    return out


STOCK_SHELL_GRESOURCE = Path("usr/share/gnome-shell/gnome-shell-theme.gresource")


def _stock_shell_gresource() -> Path | None:
    """The host's stock Shell theme. Inside a Flatpak the host's /usr is under /run/host."""
    for root in sysdeps.host_roots():
        path = root / STOCK_SHELL_GRESOURCE
        if path.is_file():
            return path
    return None


def _stock_shell_css(variant: str = "light") -> str:
    """The stock GNOME Shell stylesheet. Its asset urls are resource:// paths that
    the Shell resolves itself, so the text can be reused as-is."""
    from gi.repository import Gio

    gresource = _stock_shell_gresource()
    if gresource is None:
        raise FileNotFoundError(
            f"GNOME Shell's stock theme (/{STOCK_SHELL_GRESOURCE}) is missing. "
            "Is GNOME Shell installed?")
    res = Gio.Resource.load(str(gresource))
    data = res.lookup_data(f"/org/gnome/shell/theme/gnome-shell-{variant}.css",
                           Gio.ResourceLookupFlags.NONE)
    return data.get_data().decode()


def build_shell_overlay(profile_id: str, upstream: str, data_dir: Path | None = None) -> str | None:
    """Build ~/.local/share/themes/DeskMorph-<look>-<theme>/gnome-shell as ONE
    self-contained stylesheet: the upstream Shell theme (or the stock GNOME
    light theme when the upstream has none, or only an outdated one) followed
    by DeskMorph's per-look CSS.
    GNOME Shell does not follow @import, so nothing is imported.
    Returns the new theme name, or None if the look has no overlay."""
    data_dir = data_dir or paths.app_data_dir()
    overlay = data_dir / "shell" / f"{profile_id}.css"
    if not overlay.is_file():
        return None
    name = f"DeskMorph-{profile_id}-{upstream.replace(' ', '-')}"
    dest = paths.themes_dir() / name / "gnome-shell"
    if dest.exists():
        shutil.rmtree(dest)
    up_dir = paths.themes_dir() / upstream / "gnome-shell"
    if _modern_shell_theme(up_dir / "gnome-shell.css"):
        shutil.copytree(up_dir, dest, symlinks=True)
        base = (dest / "gnome-shell.css").read_text(errors="replace")
        (dest / "gnome-shell.css").unlink()  # may be a symlink into the upstream theme
    else:
        dest.mkdir(parents=True)
        base = _stock_shell_css("light")
    css = _hash_image_urls(substitute(overlay.read_text()), dest / "deskmorph")
    (dest / "gnome-shell.css").write_text(
        f"/* Generated by DeskMorph: {upstream or 'GNOME'} Shell theme + DeskMorph look styling. */\n"
        + base + "\n\n/* ===== DeskMorph ===== */\n" + css)
    return name


def _modern_shell_theme(css: Path) -> bool:
    """True if the stylesheet is made for GNOME Shell 43 or newer. Some
    upstream themes ship a Cinnamon or GNOME 3 stylesheet in gnome-shell/;
    its generic rules break Dash to Panel sizing and leave quick settings,
    the overview and menus unstyled, so the stock theme is used instead."""
    try:
        text = css.read_text(errors="replace")
    except OSError:
        return False
    return ".quick-settings" in text and "cinnamon" not in text.lower()


_URL_RE = re.compile(r'url\("([^"]+)"\)')


def _hash_image_urls(css: str, asset_dir: Path) -> str:
    """Copy every image the overlay uses next to the stylesheet under a name
    containing its content hash. GNOME Shell caches images by path for the
    whole session, so a changed image under the same name would never show."""
    def repl(m: re.Match) -> str:
        src = Path(m.group(1))
        if not src.is_absolute() or not src.is_file():
            return m.group(0)
        digest = hashlib.sha256(src.read_bytes()).hexdigest()[:10]
        asset_dir.mkdir(parents=True, exist_ok=True)
        dst = asset_dir / f"{src.stem}-{digest}{src.suffix}"
        if not dst.exists():
            shutil.copyfile(src, dst)
        return f'url("{dst}")'
    return _URL_RE.sub(repl, css)


SETUP_LOGOUT_HINT = ("DeskMorph downloaded the Shell extensions for all looks. Log out and back "
                     "in once to finish; after that, switching looks needs no logout.")
LIBS_RETRY_HINT = "Use the menu item “Install system libraries” to try again."
MENU_LOGOUT_HINT = ("The classic menus were installed. Log out and back in once to use them; "
                    "until then the previous menu is shown.")
MENU_UPDATE_HINT = "The classic menus were updated. Log out and back in once to load the new version."


def _tree_hash(root: Path) -> str:
    """Hash of a folder's files, ignoring compiled schemas."""
    h = hashlib.sha256()
    for f in sorted(p for p in root.rglob("*") if p.is_file()):
        if f.name == "gschemas.compiled" or "__pycache__" in f.parts:
            continue
        h.update(str(f.relative_to(root)).encode() + b"\0" + f.read_bytes())
    return h.hexdigest()


def install_bundled_extension(uuid: str, data_dir: Path | None = None) -> bool:
    """Copy an extension shipped with DeskMorph into the user's extensions
    folder and compile its settings schema. Returns True if files changed."""
    data_dir = data_dir or paths.app_data_dir()
    src = data_dir / "shell-extension" / uuid
    dst = paths.extensions_dir() / uuid
    if dst.is_dir() and _tree_hash(src) == _tree_hash(dst):
        return False
    if dst.exists():
        shutil.rmtree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("gschemas.compiled", "__pycache__"))
    schemas = dst / "schemas"
    if schemas.is_dir():
        tool = shutil.which("glib-compile-schemas")
        if not tool:
            raise RuntimeError("glib-compile-schemas is missing (package libglib2.0-bin)")
        subprocess.run([tool, str(schemas)], check=True, capture_output=True)
    return True


X11_FRAMES = "mutter-x11-frames"


def _frames_helpers(proc_dir: Path) -> list[tuple[int, str, dict[str, str]]]:
    """(pid, executable, environment) of this user's X11 frames helpers."""
    uid = os.getuid()
    found = []
    for entry in proc_dir.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            if entry.stat().st_uid != uid:
                continue
            exe = (entry / "cmdline").read_bytes().split(b"\0", 1)[0].decode(errors="replace")
            if os.path.basename(exe) != X11_FRAMES:
                continue
            env = dict(item.split("=", 1) for item in
                       (entry / "environ").read_bytes().decode(errors="replace").split("\0")
                       if "=" in item)
        except OSError:
            continue
        found.append((int(entry.name), exe, env))
    return found


def restart_x11_frames(proc_dir: Path = Path("/proc"), timeout: float = 3.0) -> bool:
    """Make the title bars of X11 (XWayland) windows follow the new theme.

    Mutter draws those title bars in a helper process that reads the GTK 4
    styling only at start-up, and Mutter does not start a new one if it
    exits. So the helper is stopped and started again here, with the same
    executable and X display. Returns True if a helper was restarted."""
    helpers = _frames_helpers(proc_dir)
    if not helpers:
        return False
    pid, exe, old_env = helpers[0]
    if not os.path.isfile(exe):
        return False  # never stop the helper if it cannot be started again
    for p, _exe, _env in helpers:
        try:
            os.kill(p, signal.SIGTERM)
        except OSError:
            pass
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and any((proc_dir / str(p)).exists() for p, _e, _v in helpers):
        time.sleep(0.05)
    env = dict(os.environ)
    for key in ("DISPLAY", "XAUTHORITY", "GDK_BACKEND"):
        if key in old_env:
            env[key] = old_env[key]
    env.setdefault("GDK_BACKEND", "x11")
    env.pop("WAYLAND_DISPLAY", None)
    subprocess.Popen([exe], env=env, start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    return True


def apply_gtk4(spec: str | None, data_dir: Path | None = None) -> None:
    """Install the libadwaita override into ~/.config/gtk-4.0 (copied, not linked,
    so it also works from inside a Flatpak)."""
    backup.clear_gtk4_override()
    if not spec:
        return
    data_dir = data_dir or paths.app_data_dir()
    cfg = paths.gtk4_config_dir()
    cfg.mkdir(parents=True, exist_ok=True)
    kind, _, name = spec.partition(":")
    if kind == "theme":
        src = paths.themes_dir() / name / "gtk-4.0"
        if not src.is_dir():
            return
        if (src / "gtk.gresource").is_file():
            # Some themes (WhiteSur) ship stub CSS importing resource:///…;
            # GTK only loads that bundle for themes selected by name, so unpack it.
            src = _unpack_gresource(src / "gtk.gresource")
        for entry in backup.GTK4_ENTRIES:
            s = src / entry
            if s.is_dir():
                shutil.copytree(s, cfg / entry, symlinks=False)
            elif s.is_file():
                shutil.copy2(s, cfg / entry)
        if not (cfg / "gtk-dark.css").exists() and (cfg / "gtk.css").exists():
            shutil.copy2(cfg / "gtk.css", cfg / "gtk-dark.css")
    elif kind == "bundled":
        css = data_dir / "gtk4" / name
        shutil.copy2(css, cfg / "gtk.css")
        shutil.copy2(css, cfg / "gtk-dark.css")


def _unpack_gresource(bundle: Path) -> Path:
    from gi.repository import Gio

    res = Gio.Resource.load(str(bundle))
    out = paths.cache_dir() / "gtk4-unpacked" / bundle.parent.parent.name
    if out.exists():
        shutil.rmtree(out)
    prefix = "/org/gnome/theme/"

    def walk(path: str) -> None:
        for child in res.enumerate_children(path, Gio.ResourceLookupFlags.NONE):
            full = path + child
            if child.endswith("/"):
                walk(full)
            else:
                dest = out / full[len(prefix):]
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(res.lookup_data(full, Gio.ResourceLookupFlags.NONE).get_data())

    walk(prefix)
    return out


def current() -> dict | None:
    f = paths.state_dir() / "current.json"
    try:
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return None


def _set_current(value: dict | None) -> None:
    f = paths.state_dir() / "current.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    if value is None:
        f.unlink(missing_ok=True)
    else:
        f.write_text(json.dumps(value))


def settings() -> dict:
    f = paths.state_dir() / "settings.json"
    try:
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return {"gtk4_override": True}


def save_settings(value: dict) -> None:
    f = paths.state_dir() / "settings.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(value))


class Applier:
    def __init__(self, dconf: Dconf | None = None, ext: ShellExtensions | None = None,
                 progress: Progress | None = None):
        self.dconf = dconf or Dconf()
        self.ext = ext or ShellExtensions(self.dconf)
        self.progress = progress or (lambda msg: None)

    # -------------------------------------------------------------- apply

    def apply(self, profile_id: str, variant: str | None = None,
              gtk4_override: bool | None = None) -> Result:
        profile = profiles.get(profile_id)
        var = profile.variant(variant)
        if gtk4_override is None:
            gtk4_override = settings().get("gtk4_override", True)
        result = Result(profile.id, var.id)

        self.progress("Saving your current layout…")
        if backup.ensure_original(self.dconf):
            self.progress("Original layout saved.")
        backup.snapshot(paths.last_snapshot_dir(), self.dconf)
        try:
            keybinding.ensure(self.dconf)
        except Exception as exc:  # non-fatal
            result.warnings.append(f"Could not add Super+Shift+R shortcut: {exc}")

        assets.ensure(profile.assets, self.progress)

        # Before the extensions: GNOME Shell loads a newly installed extension at
        # once, and a failed load is remembered until the next login.
        # The libraries of every look are installed in one request, so the
        # password is asked at most once. If the user declines, DeskMorph does
        # not ask again on its own (see install_system_libraries()).
        missing = sysdeps.missing_packages(profiles.all_extensions())
        if missing and not settings().get("sysdeps_declined"):
            self.progress("DeskMorph needs system libraries (one-time setup)…")
            try:
                sysdeps.install(missing, self.progress)
            except Exception as exc:
                st = settings()
                st["sysdeps_declined"] = True
                save_settings(st)
                result.warnings.append(f"Could not install {', '.join(missing)}: {exc}. {LIBS_RETRY_HINT}")

        self.progress("Checking Shell extensions…")
        installed = self.ext.list()
        wanted_exts = list(profile.extensions)
        menu_ready = False
        if profile.classic_menu:
            menu = profiles.CLASSIC_MENU
            changed = install_bundled_extension(menu)
            info = installed.get(menu)
            # GNOME Shell only discovers a new extension folder at login, and
            # keeps running the code it loaded until the next login.
            menu_ready = info is not None and not info.has_error
            if not menu_ready:
                result.needs_logout = True
                result.warnings.append(MENU_LOGOUT_HINT)
            elif changed:
                result.needs_logout = True
                result.warnings.append(MENU_UPDATE_HINT)
            wanted_exts.append(menu)
            if menu_ready:
                wanted_exts = [u for u in wanted_exts if u not in profile.menu_replaces]
        # One-time setup: the extensions of every look are fetched together,
        # so one logout makes all looks work and no later switch asks again.
        pending = [u for u in profiles.all_extensions()
                   if u not in installed and u != profiles.CLASSIC_MENU and not self.ext.on_disk(u)]
        if pending:
            self.progress("Downloading Shell extensions for all looks (one-time setup)…")
        for uuid in pending:
            try:
                self.ext.install(uuid, self.progress)
            except ExtensionError as exc:
                if uuid not in wanted_exts:
                    continue  # another look's extension: tried again next time
                if uuid not in profiles.OPTIONAL_EXTENSIONS:
                    raise
                wanted_exts.remove(uuid)
                result.warnings.append(
                    f"Skipped the optional extension {uuid.split('@')[0]} ({exc}). "
                    "Apply the look again to retry.")
        loaded = self.ext.list()
        if any(u not in loaded for u in wanted_exts if u != profiles.CLASSIC_MENU):
            result.needs_logout = True
            result.warnings.append(SETUP_LOGOUT_HINT)

        self.progress("Applying layout…")
        version = shell_version(self.ext)
        ini = substitute(layout_file(profile.layout, version).read_text())
        per_dir = split_ini_by_dir(ini)
        for d in profiles.MANAGED_DIRS:
            self.dconf.reset_dir(d)
        for d, dump in per_dir.items():
            self.dconf.load(d, dump)

        self.progress("Applying theme, icons, fonts and wallpaper…")
        wanted = dict(profile.settings_for(var.id))
        upstream = wanted.get(profiles.USER_THEME_NAME, "").strip("'")
        overlay = build_shell_overlay(profile.id, upstream) if upstream else None
        if overlay:
            wanted[profiles.USER_THEME_NAME] = f"'{overlay}'"
        if profiles.USER_THEME_NAME in wanted:
            # User Themes only reloads when the name changes; blank it first so
            # a rebuilt theme with the same name is picked up.
            self.dconf.write(profiles.USER_THEME_NAME, "''")
        original = backup.original_keys()
        ext_keys = {"/org/gnome/shell/enabled-extensions",
                    "/org/gnome/shell/disabled-extensions",
                    "/org/gnome/shell/disable-user-extensions"}
        for key in profiles.managed_keys():
            if key in ext_keys:
                continue
            if key in wanted:
                self.dconf.write(key, substitute(wanted[key]))
            else:
                # Keys this look does not use go back to the user's own value.
                orig = original.get(key)
                if orig is None:
                    self.dconf.reset(key)
                else:
                    self.dconf.write(key, orig)

        # The quick-switch extension is not in the managed set, so it stays
        # enabled (or disabled) exactly as the user left it.
        self.ext.set_enabled_set(wanted_exts, LAYOUT_EXTENSIONS + [USER_THEME])
        menu_hint = None
        for uuid in sysdeps.GMENU_EXTENSIONS:
            if uuid in profile.extensions and self.ext.load_failed(uuid):
                self.ext.retry(uuid)  # the library may have been installed since
        if ARCMENU in wanted_exts and DASH_TO_PANEL in wanted_exts:
            time.sleep(0.7)  # let the Shell try to load ArcMenu
            if self.ext.load_failed(ARCMENU):
                show_apps_button_as_start(self.dconf)
                menu_hint = GMENU_LOGOUT_HINT if sysdeps.gmenu_installed() else GMENU_HINT
                if sysdeps.gmenu_installed():
                    result.needs_logout = True
                result.warnings.append(menu_hint)

        apply_gtk4(var.gtk4 if gtk4_override else None)

        for uuid in wanted_exts:
            errs = self.ext.errors(uuid)
            if errs and not (uuid in sysdeps.GMENU_EXTENSIONS and
                             (menu_hint or not sysdeps.gmenu_installed())):
                result.warnings.append(f"{uuid}: {errs[-1]}")

        restart_x11_frames()
        _set_current({"profile": profile.id, "variant": var.id})
        self.progress(f"{profile.label} applied.")
        return result

    def install_system_libraries(self) -> list[str]:
        """Install the libraries every look needs, asking for the password once.
        Returns the packages that were missing."""
        missing = sysdeps.missing_packages(profiles.all_extensions())
        st = settings()
        st.pop("sysdeps_declined", None)
        save_settings(st)
        if missing:
            sysdeps.install(missing, self.progress)
        return missing

    # ------------------------------------------------------------ restore

    def _keep_companion(self, restore_fn) -> None:
        """Run a restore but keep the quick-switch extension enabled if it was."""
        had = COMPANION in self.ext.enabled()
        restore_fn()
        if had and COMPANION not in self.ext.enabled():
            self.ext.set_enabled_set([COMPANION], [COMPANION])

    def restore_original(self) -> None:
        if not backup.has_original():
            raise backup.SnapshotError("No original layout saved yet: nothing was changed.")
        self.progress("Restoring your original layout…")
        self._keep_companion(lambda: backup.restore(paths.original_snapshot_dir(), self.dconf))
        restart_x11_frames()
        _set_current(None)
        self.progress("Original layout restored.")

    def revert_last(self, previous: dict | None) -> None:
        self.progress("Reverting to previous look…")
        self._keep_companion(lambda: backup.restore(paths.last_snapshot_dir(), self.dconf))
        restart_x11_frames()
        _set_current(previous)
        self.progress("Reverted.")

    # ---------------------------------------------------------- companion

    def install_companion(self, data_dir: Path | None = None) -> bool:
        """Copy the quick-switch extension into the user's extensions folder and
        enable it. Returns True if a logout is needed before it shows up."""
        data_dir = data_dir or paths.app_data_dir()
        install_bundled_extension(COMPANION, data_dir)
        self.ext.set_enabled_set([COMPANION], [COMPANION])
        # A brand-new extension folder is only discovered by GNOME Shell on login.
        return not self.ext.is_installed(COMPANION)
