"""DeskMorph tests. Run: python3 -m unittest discover -s tests

No test touches the real desktop: dconf and GNOME Shell are replaced by
in-memory fakes and all XDG directories point into a temporary folder.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
os.environ["DESKMORPH_DATA"] = str(ROOT / "data")

from deskmorph import applier, assets, backup, keybinding, paths, profiles, sysdeps  # noqa: E402
from deskmorph.dconf import format_dump, parse_dump, parse_strv  # noqa: E402
from deskmorph.extensions import COMPANION, LAYOUT_EXTENSIONS, USER_THEME, ShellExtensions  # noqa: E402


class FakeDconf:
    """In-memory dconf with the same API as deskmorph.dconf.Dconf."""

    def __init__(self, initial: dict[str, str] | None = None):
        self.db: dict[str, str] = dict(initial or {})

    def read(self, key):
        return self.db.get(key)

    def write(self, key, value):
        self.db[key] = value

    def reset(self, key):
        self.db.pop(key, None)

    def reset_dir(self, path):
        path = path if path.endswith("/") else path + "/"
        for k in [k for k in self.db if k.startswith(path)]:
            del self.db[k]

    def dump(self, path):
        path = path if path.endswith("/") else path + "/"
        sections: dict[str, dict[str, str]] = {}
        for k, v in sorted(self.db.items()):
            if k.startswith(path):
                rel = k[len(path):]
                d, _, name = rel.rpartition("/")
                sections.setdefault(d or "/", {})[name] = v
        return format_dump(sections)

    def load(self, path, text):
        path = path if path.endswith("/") else path + "/"
        for section, items in parse_dump(text).items():
            base = path if section == "/" else path + section.strip("/") + "/"
            for k, v in items.items():
                self.db[base + k] = v


class FakeExt(ShellExtensions):
    def __init__(self, dconf, installed=()):
        self.dconf = dconf
        self._proxy = None
        self.needs_logout = False
        self.installed = set(installed)
        self.install_calls = []

    def list(self):
        from deskmorph.extensions import ExtInfo
        en = set(self.enabled())
        return {u: ExtInfo(u, 1, u in en, False, True) for u in self.installed}

    def install(self, uuid, progress=None):
        self.install_calls.append(uuid)
        self.installed.add(uuid)

    def shell_version(self):
        return "48.7"


ORIGINAL = {
    "/org/gnome/desktop/interface/gtk-theme": "'Adwaita'",
    "/org/gnome/desktop/interface/icon-theme": "'Adwaita'",
    "/org/gnome/desktop/interface/font-name": "'Cantarell 11'",
    "/org/gnome/desktop/wm/preferences/button-layout": "'appmenu:close'",
    "/org/gnome/desktop/background/picture-uri": "'file:///usr/share/images/bg.xml'",
    "/org/gnome/shell/enabled-extensions": "['dash-to-dock@micxgx.gmail.com', 'other@example.com']",
    "/org/gnome/shell/extensions/dash-to-dock/dock-position": "'LEFT'",
    "/org/gnome/shell/extensions/dash-to-dock/dash-max-icon-size": "32",
    "/org/gnome/desktop/peripherals/mouse/speed": "0.5",  # unrelated key
}


class TempHome(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {
            "XDG_DATA_HOME": str(t / "data"),
            "XDG_CONFIG_HOME": str(t / "config"),
            "XDG_CACHE_HOME": str(t / "cache"),
            "DESKMORPH_STATE_DIR": str(t / "state"),
        })
        self.env.start()
        os.environ.pop("FLATPAK_ID", None)
        # Never ask for a real admin password or touch system packages.
        self.gmenu = True
        self.sys_install = mock.Mock()
        self.sys_patches = [
            mock.patch.object(sysdeps, "gmenu_installed", lambda: self.gmenu),
            mock.patch.object(sysdeps, "gnome_desktop_installed", lambda: True),
            mock.patch.object(sysdeps, "install", self.sys_install),
            # CI machines have no GNOME Shell, so no stock Shell stylesheet.
            mock.patch.object(applier, "restart_x11_frames", lambda: False),
            mock.patch.object(applier, "_stock_shell_css",
                              lambda variant="light": "/* stock GNOME Shell */\n"),
        ]
        for patch in self.sys_patches:
            patch.start()

    def tearDown(self):
        for patch in self.sys_patches:
            patch.stop()
        self.env.stop()
        self.tmp.cleanup()


# --------------------------------------------------------------------- data

class DataTests(unittest.TestCase):
    def test_profiles_reference_existing_data(self):
        manifest = assets.load_manifest()
        for p in profiles.PROFILES:
            for a in p.assets:
                self.assertIn(a, manifest, f"{p.id}: unknown asset {a}")
            self.assertTrue(applier.layout_file(p.layout, "48").is_file())
            self.assertTrue((ROOT / "data" / "previews" / f"{p.id}.png").is_file())
            self.assertIn(USER_THEME, p.extensions)
            for v in p.variants:
                if v.gtk4 and v.gtk4.startswith("bundled:"):
                    self.assertTrue((ROOT / "data" / "gtk4" / v.gtk4.split(":", 1)[1]).is_file())
                for key in p.settings_for(v.id):
                    self.assertIn(key, profiles.managed_keys())
        self.assertTrue((ROOT / "data" / "previews" / "original.png").is_file())

    def test_layout_extensions_are_managed(self):
        for p in profiles.PROFILES:
            for u in p.extensions:
                self.assertTrue(u in LAYOUT_EXTENSIONS or u == USER_THEME, u)

    def test_layout_sections_map_to_managed_dirs(self):
        for p in profiles.PROFILES:
            text = applier.layout_file(p.layout, "48").read_text()
            for d in applier.split_ini_by_dir(text):
                self.assertIn(d, profiles.MANAGED_DIRS, f"{p.id}: {d}")

    def test_dash_to_panel_json_is_valid(self):
        for name in ("redmond11", "luna", "classic98"):
            sections = parse_dump(applier.layout_file(name, "48").read_text())
            for key in ("panel-element-positions", "panel-sizes", "panel-positions"):
                raw = sections["dash-to-panel"][key]
                value = json.loads(raw.strip("'"))
                self.assertIn("0", value)

    def test_manifest_remote_assets_are_pinned(self):
        for a in assets.load_manifest().values():
            if a.format != "bundled":
                self.assertRegex(a.sha256 or "", r"^[0-9a-f]{64}$", a.id)
                self.assertTrue(a.url.startswith(("https://", "http://deb.debian.org")), a.id)
                self.assertNotIn("/master", a.url)
                self.assertNotIn("/main/", a.url.replace("/pool/main/", ""))
            for p in a.provides:
                self.assertIn(p.split("/")[0], ("themes", "icons", "sounds", "fonts",
                                                 "backgrounds", "state"))

    def test_layout_file_fallback(self):
        self.assertEqual(applier.layout_file("luna", "50.1").parent.name, "48")
        self.assertEqual(applier.layout_file("luna", "40").parent.name, "48")


# ------------------------------------------------------------------- helpers

class HelperTests(unittest.TestCase):
    def test_parse_strv(self):
        self.assertEqual(parse_strv("['a', 'b']"), ["a", "b"])
        self.assertEqual(parse_strv("@as []"), [])
        self.assertEqual(parse_strv(None), [])

    def test_dump_round_trip_keeps_colons(self):
        text = "[/]\nbutton-layout='appmenu:close'\n\n[sub]\nx=1\n"
        self.assertEqual(parse_dump(text)["/"]["button-layout"], "'appmenu:close'")
        self.assertEqual(parse_dump(format_dump(parse_dump(text))), parse_dump(text))

    def test_split_ini_by_dir(self):
        out = applier.split_ini_by_dir("[arcmenu]\na=1\n\n[blur-my-shell/panel]\nblur=true\n")
        self.assertEqual(parse_dump(out["/org/gnome/shell/extensions/arcmenu/"]), {"/": {"a": "1"}})
        self.assertEqual(parse_dump(out["/org/gnome/shell/extensions/blur-my-shell/"]),
                         {"panel": {"blur": "true"}})

    def test_set_enabled_set_keeps_unmanaged(self):
        d = FakeDconf({"/org/gnome/shell/enabled-extensions":
                       "['dash-to-dock@micxgx.gmail.com', 'mine@x', 'deskmorph@deskmorph.github.io']"})
        ext = FakeExt(d)
        ext.set_enabled_set(["dash-to-panel@jderose9.github.com"], LAYOUT_EXTENSIONS)
        self.assertEqual(ext.enabled(), ["mine@x", COMPANION, "dash-to-panel@jderose9.github.com"])


class DebTests(TempHome):
    def _make_deb(self, path: Path):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:xz") as tar:
            def add(name, content=b"", link=None):
                ti = tarfile.TarInfo(name)
                if link:
                    ti.type, ti.linkname = tarfile.SYMTYPE, link
                else:
                    ti.size = len(content)
                tar.addfile(ti, io.BytesIO(content) if not link else None)
            add("./usr/share/icons/t/index.theme", b"[Icon Theme]\n")
            add("./usr/share/icons/t/abs-link", link="/usr/share/icons/t/index.theme")
        payload = data.getvalue()

        def member(name, blob):
            hdr = f"{name:<16}{0:<12}{0:<6}{0:<6}{100644:<8}{len(blob):<10}`\n".encode()
            return hdr + blob + (b"\n" if len(blob) % 2 else b"")

        path.write_bytes(b"!<arch>\n" + member("debian-binary", b"2.0\n")
                         + member("data.tar.xz", payload))

    def test_deb_extract_relativizes_links(self):
        deb = Path(self.tmp.name) / "x.deb"
        self._make_deb(deb)
        out = Path(self.tmp.name) / "out"
        out.mkdir()
        assets._extract_deb(deb, out)
        link = out / "usr/share/icons/t/abs-link"
        self.assertTrue(link.is_symlink())
        self.assertFalse(os.readlink(link).startswith("/"))
        self.assertEqual(link.read_text(), "[Icon Theme]\n")

    def test_checksum_mismatch_rejected(self):
        a = assets.Asset("x", "X", "file", [], [], url="file:///etc/hostname",
                         sha256="0" * 64)
        with self.assertRaises(assets.AssetError):
            assets.fetch(a)


# ------------------------------------------------------------- apply/restore

class ApplyRestoreTests(TempHome):
    def make(self):
        d = FakeDconf(ORIGINAL)
        ext = FakeExt(d, installed={"dash-to-dock@micxgx.gmail.com", "other@example.com"})
        ap = applier.Applier(dconf=d, ext=ext)
        return d, ext, ap

    def apply(self, ap, *args, **kw):
        with mock.patch.object(assets, "ensure"):
            return ap.apply(*args, **kw)

    def test_original_snapshot_is_write_once(self):
        d, _, ap = self.make()
        self.apply(ap, "luna")
        first = backup.load(paths.original_snapshot_dir())
        self.apply(ap, "redmond11", "dark")
        second = backup.load(paths.original_snapshot_dir())
        self.assertEqual(first, second)
        self.assertEqual(first["keys"]["/org/gnome/desktop/interface/gtk-theme"], "'Adwaita'")

    def test_apply_writes_look_and_layout(self):
        d, ext, ap = self.make()
        self.apply(ap, "redmond11", "dark")
        self.assertEqual(d.read("/org/gnome/desktop/interface/gtk-theme"), "'Fluent-Dark'")
        self.assertEqual(d.read("/org/gnome/desktop/wm/preferences/button-layout"),
                         "':minimize,maximize,close'")
        self.assertIn(str(paths.backgrounds_dir()), d.read("/org/gnome/desktop/background/picture-uri"))
        self.assertIn(str(paths.state_dir()), d.read("/org/gnome/shell/extensions/arcmenu/menu-button-icon"))
        en = ext.enabled()
        self.assertNotIn("dash-to-dock@micxgx.gmail.com", en)
        self.assertIn("other@example.com", en)
        self.assertIn("dash-to-panel@jderose9.github.com", en)
        self.assertIn("arcmenu@arcmenu.com", en)
        self.assertIn("dash-to-panel@jderose9.github.com", ext.install_calls)
        self.assertEqual(applier.current(), {"profile": "redmond11", "variant": "dark"})
        self.assertTrue(keybinding.is_installed(d))
        # old dash-to-dock tweaks are cleared so layouts never mix
        self.assertIsNone(d.read("/org/gnome/shell/extensions/dash-to-dock/dock-position"))

    def test_switching_resets_keys_unused_by_new_look(self):
        d, _, ap = self.make()
        self.apply(ap, "classic98")
        self.assertEqual(d.read("/org/gnome/desktop/sound/theme-name"), "'Chicago95'")
        self.apply(ap, "cupertino")
        self.assertIsNone(d.read("/org/gnome/desktop/sound/theme-name"))
        self.assertIsNone(d.read("/org/gnome/shell/extensions/arcmenu/menu-layout"))
        self.assertEqual(d.read("/org/gnome/shell/extensions/dash-to-dock/dock-position"), "'BOTTOM'")

    def test_restore_returns_exact_original(self):
        d, _, ap = self.make()
        self.apply(ap, "human")
        self.apply(ap, "luna")
        ap.restore_original()
        expected = dict(ORIGINAL)
        # the panic shortcut is intentionally kept
        got = {k: v for k, v in d.db.items() if "media-keys" not in k}
        self.assertEqual(got, expected)
        self.assertIsNone(applier.current())

    def test_revert_last(self):
        d, _, ap = self.make()
        self.apply(ap, "human")
        after_human = {k: v for k, v in d.db.items()}
        self.apply(ap, "redmond11")
        ap.revert_last({"profile": "human", "variant": "default"})
        self.assertEqual(d.db, after_human)
        self.assertEqual(applier.current()["profile"], "human")

    def test_gtk4_override_backed_up_and_restored(self):
        d, _, ap = self.make()
        cfg = paths.gtk4_config_dir()
        cfg.mkdir(parents=True)
        (cfg / "gtk.css").write_text("/* mine */")
        self.apply(ap, "luna")
        self.assertIn("luna", (cfg / "gtk.css").read_text())
        ap.restore_original()
        self.assertEqual((cfg / "gtk.css").read_text(), "/* mine */")
        self.assertFalse((cfg / "gtk-dark.css").exists())

    def test_gtk4_override_can_be_disabled(self):
        d, _, ap = self.make()
        self.apply(ap, "luna", gtk4_override=False)
        self.assertFalse((paths.gtk4_config_dir() / "gtk.css").exists())

    def test_companion_survives_restore(self):
        d, ext, ap = self.make()
        self.apply(ap, "luna")
        ext.installed.add(COMPANION)
        ext.set_enabled_set([COMPANION], [COMPANION])
        ap.restore_original()
        self.assertIn(COMPANION, ext.enabled())

    def test_gmenu_installed_on_demand(self):
        _, _, ap = self.make()
        self.gmenu = False

        def fake_install(names, progress=None):
            self.gmenu = True
        self.sys_install.side_effect = fake_install
        res = self.apply(ap, "redmond11")
        self.sys_install.assert_called_once()
        self.assertEqual(self.sys_install.call_args[0][0], [sysdeps.GMENU_PACKAGE])
        self.assertFalse(any("gmenu" in w.lower() for w in res.warnings))

    def test_gmenu_installed_before_extensions(self):
        _, ext, ap = self.make()
        self.gmenu = False
        order = []
        self.sys_install.side_effect = lambda names, progress=None: order.append("gmenu")
        real = ext.list
        ext.list = lambda: (order.append("ext"), real())[1]
        self.apply(ap, "classic98")
        self.assertEqual(order[:2], ["gmenu", "ext"])

    def test_desktop_icons_library_installed_on_demand(self):
        _, _, ap = self.make()
        with mock.patch.object(sysdeps, "gnome_desktop_installed", lambda: False):
            self.apply(ap, "cupertino")
        self.sys_install.assert_called_once()
        self.assertEqual(self.sys_install.call_args[0][0], [sysdeps.GNOME_DESKTOP_PACKAGE])

    def test_classic_menu_keeps_old_menu_until_loaded(self):
        d, ext, ap = self.make()
        res = self.apply(ap, "classic98")
        enabled = parse_strv(d.read("/org/gnome/shell/enabled-extensions"))
        self.assertIn(profiles.CLASSIC_MENU, enabled)
        self.assertIn(profiles.ARCMENU, enabled)  # fallback until the next login
        self.assertIn(applier.MENU_LOGOUT_HINT, res.warnings)
        self.assertTrue(res.needs_logout)
        dst = paths.extensions_dir() / profiles.CLASSIC_MENU
        self.assertTrue((dst / "extension.js").is_file())
        self.assertTrue((dst / "schemas" / "gschemas.compiled").is_file())
        self.assertEqual(d.read("/org/gnome/shell/extensions/deskmorph-menu/style"), "'win98'")

    def test_classic_menu_replaces_old_menu_once_loaded(self):
        d, ext, ap = self.make()
        applier.install_bundled_extension(profiles.CLASSIC_MENU)
        ext.installed.add(profiles.CLASSIC_MENU)
        res = self.apply(ap, "human")
        enabled = parse_strv(d.read("/org/gnome/shell/enabled-extensions"))
        self.assertIn(profiles.CLASSIC_MENU, enabled)
        self.assertNotIn(profiles.APPS_MENU, enabled)
        self.assertNotIn(profiles.PLACES_MENU, enabled)
        self.assertNotIn(applier.MENU_LOGOUT_HINT, res.warnings)
        self.assertNotIn(applier.MENU_UPDATE_HINT, res.warnings)

    def test_classic_menu_replaces_match_profiles(self):
        for p in profiles.PROFILES:
            if not p.classic_menu:
                continue
            ini = applier.layout_file(p.layout, "48").read_text()
            dirs = applier.split_ini_by_dir(ini)
            items = parse_dump(dirs["/org/gnome/shell/extensions/deskmorph-menu/"])["/"]
            self.assertEqual(items["style"], f"'{p.classic_menu}'")
            self.assertEqual(parse_strv(items["replaces"]), p.menu_replaces, p.id)

    def test_bundled_extension_copied_only_when_changed(self):
        self.assertTrue(applier.install_bundled_extension(profiles.CLASSIC_MENU))
        self.assertFalse(applier.install_bundled_extension(profiles.CLASSIC_MENU))

    def test_optional_extension_failure_does_not_block_look(self):
        from deskmorph.extensions import ExtensionError
        _, ext, ap = self.make()
        real_install = ext.install

        def install(uuid, progress=None):
            if uuid == profiles.JUST_PERFECTION:
                raise ExtensionError("Timeout was reached")
            real_install(uuid, progress)
        ext.install = install
        res = self.apply(ap, "cupertino")
        self.assertNotIn(profiles.JUST_PERFECTION, ext.enabled())
        self.assertIn("dash-to-dock@micxgx.gmail.com", ext.enabled())
        self.assertTrue(any("just-perfection" in w for w in res.warnings))

    def test_required_extension_failure_stops_apply(self):
        from deskmorph.extensions import ExtensionError
        _, ext, ap = self.make()
        real_install = ext.install

        def install(uuid, progress=None):
            if uuid == "blur-my-shell@aunetx":  # required, not installed yet
                raise ExtensionError("cancelled")
            real_install(uuid, progress)
        ext.install = install
        with self.assertRaises(ExtensionError):
            self.apply(ap, "cupertino")

    def test_libraries_of_all_looks_in_one_request(self):
        _, _, ap = self.make()
        self.gmenu = False
        with mock.patch.object(sysdeps, "gnome_desktop_installed", lambda: False):
            self.apply(ap, "cupertino")  # needs neither itself
        self.sys_install.assert_called_once()
        self.assertEqual(sorted(self.sys_install.call_args[0][0]),
                         sorted([sysdeps.GMENU_PACKAGE, sysdeps.GNOME_DESKTOP_PACKAGE]))

    def test_declined_libraries_are_not_asked_again(self):
        _, _, ap = self.make()
        self.gmenu = False
        self.sys_install.side_effect = sysdeps.SysDepError("the installation was cancelled")
        res = self.apply(ap, "luna")
        self.assertTrue(any(applier.LIBS_RETRY_HINT in w for w in res.warnings))
        self.apply(ap, "classic98")
        self.sys_install.assert_called_once()
        self.sys_install.side_effect = None
        ap.install_system_libraries()  # the menu item asks again
        self.assertEqual(self.sys_install.call_count, 2)

    def test_extensions_of_all_looks_fetched_at_once(self):
        _, ext, ap = self.make()
        self.apply(ap, "luna")
        for uuid in ("blur-my-shell@aunetx", "globalmenu@ShiroOSL.github.io", "ding@rastersoft.com"):
            self.assertIn(uuid, ext.install_calls)
        calls = len(ext.install_calls)
        self.apply(ap, "cupertino")
        self.assertEqual(len(ext.install_calls), calls)  # nothing new to fetch

    def test_start_menu_needs_logout_after_fresh_install(self):
        _, ext, ap = self.make()
        ext.load_failed = lambda uuid: uuid == "arcmenu@arcmenu.com"
        res = self.apply(ap, "luna")
        self.assertTrue(res.needs_logout)
        self.assertIn(applier.GMENU_LOGOUT_HINT, res.warnings)

    def test_start_menu_fallback_when_arcmenu_fails(self):
        d, ext, ap = self.make()
        self.gmenu = False
        self.sys_install.side_effect = sysdeps.SysDepError("cancelled")
        ext.load_failed = lambda uuid: uuid == "arcmenu@arcmenu.com"
        res = self.apply(ap, "redmond11")
        self.assertTrue(any("gir1.2-gmenu-3.0" in w for w in res.warnings))
        raw = d.read("/org/gnome/shell/extensions/dash-to-panel/panel-element-positions")
        mon = json.loads(raw.strip("'"))["0"]
        names = [e["element"] for e in mon]
        btn = mon[names.index("showAppsButton")]
        self.assertTrue(btn["visible"])
        self.assertEqual(names.index("showAppsButton") + 1, names.index("taskbar"))
        self.assertEqual(btn["position"], "centerMonitor")

    def test_cupertino_terminal_substituted(self):
        d, _, ap = self.make()
        self.apply(ap, "cupertino")
        self.assertNotIn("{", d.read("/org/gnome/shell/extensions/globalmenu/terminal-command"))

    def test_restore_clears_dirs_added_after_snapshot(self):
        d, _, ap = self.make()
        self.apply(ap, "luna")
        meta_file = paths.original_snapshot_dir() / "snapshot.json"
        meta = json.loads(meta_file.read_text())
        del meta["dirs"]["/org/gnome/shell/extensions/globalmenu/"]
        meta_file.write_text(json.dumps(meta))
        self.apply(ap, "cupertino")
        ap.restore_original()
        self.assertFalse(any("globalmenu" in k for k in d.db))

    def test_restore_without_snapshot_fails_safely(self):
        d, _, ap = self.make()
        with self.assertRaises(backup.SnapshotError):
            ap.restore_original()
        self.assertEqual(d.db, ORIGINAL)

    def test_failed_asset_install_leaves_desktop_untouched(self):
        d, _, ap = self.make()
        with mock.patch.object(assets, "ensure", side_effect=assets.AssetError("offline")):
            with self.assertRaises(assets.AssetError):
                ap.apply("luna")
        got = {k: v for k, v in d.db.items() if "media-keys" not in k}
        self.assertEqual(got, ORIGINAL)




class X11FramesTests(unittest.TestCase):
    def test_restarts_only_own_frames_helper(self):
        with tempfile.TemporaryDirectory() as d:
            proc = Path(d) / "proc"
            exe = Path(d) / "mutter-x11-frames"
            exe.write_text("")
            for pid, argv in (("101", f"{exe}\0".encode()),
                              ("102", b"/usr/bin/gnome-shell\0")):
                (proc / pid).mkdir(parents=True)
                (proc / pid / "cmdline").write_bytes(argv)
                (proc / pid / "environ").write_bytes(b"DISPLAY=:7\0GDK_BACKEND=x11\0")

            def kill(pid, _sig):
                shutil.rmtree(proc / str(pid))  # the helper exits

            with mock.patch.object(applier.os, "kill", side_effect=kill) as k, \
                    mock.patch.object(applier.subprocess, "Popen") as popen:
                self.assertTrue(applier.restart_x11_frames(proc))
            k.assert_called_once_with(101, applier.signal.SIGTERM)
            argv, kwargs = popen.call_args
            self.assertEqual(argv[0], [str(exe)])
            self.assertEqual(kwargs["env"]["DISPLAY"], ":7")
            self.assertNotIn("WAYLAND_DISPLAY", kwargs["env"])

    def test_no_helper_no_action(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(applier.subprocess, "Popen") as popen:
            self.assertFalse(applier.restart_x11_frames(Path(d)))
            popen.assert_not_called()


class HostRootTests(unittest.TestCase):
    """Inside a Flatpak, host files are found under /run/host."""

    def test_stock_shell_gresource_under_host_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = Path(tmp) / "run-host"
            res = host / applier.STOCK_SHELL_GRESOURCE
            res.parent.mkdir(parents=True)
            res.write_bytes(b"")
            with mock.patch.object(sysdeps, "host_roots", return_value=[host, Path(tmp) / "none"]):
                self.assertEqual(applier._stock_shell_gresource(), res)
            with mock.patch.object(sysdeps, "host_roots", return_value=[Path(tmp) / "none"]):
                self.assertIsNone(applier._stock_shell_gresource())

    def test_host_roots_in_flatpak(self):
        with mock.patch.object(sysdeps.os.path, "exists", side_effect=lambda p: p == "/.flatpak-info"):
            self.assertEqual(sysdeps.host_roots(), [Path("/run/host"), Path("/")])


class ShellShimTests(unittest.TestCase):
    """Install scripts must see the host Shell version even without gnome-shell (Flatpak)."""

    def test_shim_reports_version_when_shell_missing(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(assets.shutil, "which", return_value=None):
            bindir = assets._shell_shim(Path(d), version=lambda: "48.7")
            out = subprocess.run([str(bindir / "gnome-shell"), "--version"],
                                 capture_output=True, text=True, check=True).stdout
            self.assertEqual(out.strip(), "GNOME Shell 48.7")

    def test_no_shim_when_shell_present(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(assets.shutil, "which", return_value="/usr/bin/gnome-shell"):
            self.assertIsNone(assets._shell_shim(Path(d), version=lambda: "48"))

if __name__ == "__main__":
    unittest.main()
