"""GTK 4 / libadwaita user interface."""

from __future__ import annotations

import sys
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from . import APP_ID, APP_NAME, VERSION, applier, assets, backup, doctor, paths, profiles  # noqa: E402

REVERT_SECONDS = 15


class LookCard(Gtk.Box):
    def __init__(self, win: "MainWindow", profile: profiles.Profile):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.win = win
        self.profile = profile
        self.add_css_class("card")
        self.set_overflow(Gtk.Overflow.HIDDEN)  # preview follows the theme's card radius
        self.set_size_request(340, -1)

        preview = Gtk.Picture.new_for_filename(str(_preview_path(profile.id)))
        preview.set_content_fit(Gtk.ContentFit.COVER)
        preview.add_css_class("dm-preview")
        click = Gtk.GestureClick()
        click.connect("released", lambda *a: win.show_preview(profile))
        preview.add_controller(click)
        preview.set_cursor(Gdk_cursor("pointer"))
        preview.set_tooltip_text("Click to preview")
        self.append(_aspect(preview))

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        body.set_margin_start(14)
        body.set_margin_end(14)
        body.set_margin_bottom(14)
        title = Gtk.Label(label=profile.label, xalign=0)
        title.add_css_class("title-3")
        body.append(title)
        sub = Gtk.Label(label=f"Inspired by {profile.inspired_by}", xalign=0)
        sub.add_css_class("dim-label")
        sub.add_css_class("caption")
        body.append(sub)
        desc = Gtk.Label(label=profile.description, xalign=0, wrap=True)
        desc.set_max_width_chars(34)
        body.append(desc)

        row = Gtk.Box(spacing=6)
        row.set_margin_top(8)
        self.variant_dd = None
        if len(profile.variants) > 1:
            self.variant_dd = Gtk.DropDown.new_from_strings([v.label for v in profile.variants])
            self.variant_dd.set_tooltip_text("Light or dark variant")
            row.append(self.variant_dd)
        self.badge = Gtk.Label(xalign=0, hexpand=True)
        self.badge.add_css_class("caption")
        self.badge.add_css_class("success")
        row.append(self.badge)
        prev_btn = Gtk.Button(label="Preview")
        prev_btn.connect("clicked", lambda *_: win.show_preview(profile))
        row.append(prev_btn)
        self.apply_btn = Gtk.Button(label="Apply")
        self.apply_btn.add_css_class("suggested-action")
        self.apply_btn.set_size_request(96, -1)
        self.active = False
        self.apply_btn.connect("clicked", lambda *_: win.apply(profile.id, self.variant_id()))
        row.append(self.apply_btn)
        body.append(row)
        self.append(body)

    def set_working(self, working: bool) -> None:
        if working:
            box = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
            box.append(Adw.Spinner() if hasattr(Adw, "Spinner") else Gtk.Spinner(spinning=True))
            box.append(Gtk.Label(label="Applying…"))
            self.apply_btn.set_child(box)
        else:
            self.apply_btn.set_label("Re-apply" if self.active else "Apply")

    def variant_id(self) -> str:
        if self.variant_dd is None:
            return self.profile.variants[0].id
        return self.profile.variants[self.variant_dd.get_selected()].id

    def set_current(self, cur: dict | None) -> None:
        active = bool(cur and cur.get("profile") == self.profile.id)
        self.active = active
        self.apply_btn.set_label("Re-apply" if active else "Apply")
        if active:
            self.apply_btn.remove_css_class("suggested-action")
        else:
            self.apply_btn.add_css_class("suggested-action")
        self.badge.set_label("● Active" if active else "")
        if active:
            self.add_css_class("dm-active")
        else:
            self.remove_css_class("dm-active")
        if active and self.variant_dd is not None:
            for i, v in enumerate(self.profile.variants):
                if v.id == cur.get("variant"):
                    self.variant_dd.set_selected(i)


def Gdk_cursor(name: str):
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk

    return Gdk.Cursor.new_from_name(name, None)


def _aspect(picture: Gtk.Picture) -> Gtk.Widget:
    """Preview filling the card width; height matches 16:9 at the default size."""
    picture.set_can_shrink(True)
    picture.set_hexpand(True)
    picture.set_size_request(-1, 230)
    return picture


def _preview_path(profile_id: str):
    return paths.app_data_dir() / "previews" / f"{profile_id}.png"


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application):
        super().__init__(application=app, title=APP_NAME)
        self.set_default_size(900, 820)
        self.busy = False

        self.toasts = Adw.ToastOverlay()
        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title=APP_NAME)
        header.set_title_widget(self.title)
        menu = Gio.Menu()
        menu.append("Download all looks (offline use)", "app.fetch-all")
        menu.append("Theme libadwaita apps", "app.gtk4-override")
        menu.append("Add quick switch to top bar", "app.quick-switch")
        menu.append("Install system libraries", "app.install-libs")
        menu.append("System check", "app.doctor")
        menu.append("About DeskMorph", "app.about")
        mbtn = Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu)
        mbtn.set_tooltip_text("Main menu")
        header.pack_end(mbtn)
        view.add_top_bar(header)

        self.banner = Adw.Banner(title="Log out and back in once to activate the new Shell extensions.",
                                 button_label="Log Out")
        self.banner.connect("button-clicked", lambda *_: _log_out())
        view.add_top_bar(self.banner)

        # Progress bar pinned to the bottom of the window, visible without scrolling.
        self.status_revealer = Gtk.Revealer(
            transition_type=Gtk.RevealerTransitionType.SLIDE_UP, reveal_child=False)
        status = Gtk.Box(spacing=12)
        status.add_css_class("dm-status")
        self.spinner = Adw.Spinner() if hasattr(Adw, "Spinner") else Gtk.Spinner(spinning=True)
        self.spinner.set_size_request(20, 20)
        status.append(self.spinner)
        self.status_label = Gtk.Label(xalign=0, hexpand=True, wrap=True)
        status.append(self.status_label)
        self.status_revealer.set_child(status)
        view.add_bottom_bar(self.status_revealer)

        scroller = Gtk.ScrolledWindow(vexpand=True)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        for m in ("top", "bottom", "start", "end"):
            getattr(outer, f"set_margin_{m}")(24)

        intro = Gtk.Label(xalign=0, wrap=True, label=(
            "Pick a look. Theme, icons, cursor, fonts, wallpaper, panels, taskbar and "
            "start menu all change in one click. Your original layout is saved before "
            "the first change and can be restored any time (or press Super+Shift+R)."))
        intro.add_css_class("dim-label")
        outer.append(intro)

        grid = Gtk.Grid(row_spacing=18, column_spacing=18, column_homogeneous=True)
        self.cards = []
        widgets = []
        for p in profiles.PROFILES:
            card = LookCard(self, p)
            self.cards.append(card)
            widgets.append(card)
        widgets.append(self._original_card())
        for i, w in enumerate(widgets):  # two cards per row
            w.set_hexpand(True)
            grid.attach(w, i % 2, i // 2, 1, 1)
        outer.append(grid)


        scroller.set_child(outer)
        view.set_content(scroller)
        self.toasts.set_child(view)
        self.set_content(self.toasts)
        self.refresh()

    def _original_card(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.add_css_class("card")
        box.set_overflow(Gtk.Overflow.HIDDEN)
        self.original_card = box
        pic = Gtk.Picture.new_for_filename(str(_preview_path("original")))
        pic.set_content_fit(Gtk.ContentFit.COVER)
        pic.add_css_class("dm-preview")
        box.append(_aspect(pic))
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for m in ("start", "end", "bottom"):
            getattr(body, f"set_margin_{m}")(14)
        t = Gtk.Label(label="My Original Layout", xalign=0)
        t.add_css_class("title-3")
        body.append(t)
        self.original_info = Gtk.Label(xalign=0, wrap=True)
        self.original_info.add_css_class("dim-label")
        self.original_info.add_css_class("caption")
        body.append(self.original_info)
        d = Gtk.Label(xalign=0, wrap=True, max_width_chars=34,
                      label="Exactly how your desktop looked before DeskMorph changed anything.")
        body.append(d)
        row = Gtk.Box(spacing=6, margin_top=8, halign=Gtk.Align.END)
        self.restore_btn = Gtk.Button(label="Restore")
        self.restore_btn.add_css_class("destructive-action")
        self.restore_btn.connect("clicked", lambda *_: self.restore())
        row.append(self.restore_btn)
        body.append(row)
        box.append(body)
        return box

    # ---------------------------------------------------------------- state

    def refresh(self) -> None:
        cur = applier.current()
        if cur:
            p = profiles.get(cur["profile"])
            var = p.variant(cur.get("variant"))
            extra = f" ({var.label})" if len(p.variants) > 1 else ""
            self.title.set_subtitle(f"Current look: {p.label}{extra}")
        else:
            self.title.set_subtitle("Current look: your original layout")
        for c in self.cards:
            c.set_current(cur)
        if backup.has_original():
            meta = backup.load(paths.original_snapshot_dir())
            self.original_info.set_label(f"Saved {meta['created'][:16].replace('T', ' ')}"
                                         + ("  ● Active" if cur is None else ""))
            self.restore_btn.set_sensitive(cur is not None)
        else:
            self.original_info.set_label("Will be saved automatically before your first switch")
            self.restore_btn.set_sensitive(False)
        if cur is None:
            self.original_card.add_css_class("dm-active")
        else:
            self.original_card.remove_css_class("dm-active")

    def set_busy(self, busy: bool, msg: str = "") -> None:
        self.busy = busy
        for c in self.cards:
            c.apply_btn.set_sensitive(not busy)
        if busy:
            self.restore_btn.set_sensitive(False)
        self.status_revealer.set_reveal_child(busy)
        self.status_label.set_label(msg)
        if not busy:
            for c in self.cards:
                c.set_working(False)
        if not busy:
            self.refresh()

    def progress(self, msg: str) -> None:
        GLib.idle_add(self.status_label.set_label, msg)

    def toast(self, msg: str, timeout: int = 4) -> None:
        self.toasts.add_toast(Adw.Toast(title=msg, timeout=timeout))

    def _applier(self) -> applier.Applier:
        # Build it on the worker thread: connecting to the Shell's extension
        # service may first have to start it, which blocks for seconds.
        return applier.Applier(progress=self.progress)

    def _run(self, work, done) -> None:
        def worker():
            try:
                res = work()
                GLib.idle_add(done, res, None)
            except Exception as exc:
                GLib.idle_add(done, None, exc)

        threading.Thread(target=worker, daemon=True).start()

    def error(self, title: str, exc: Exception) -> None:
        dlg = Adw.AlertDialog(heading=title, body=str(exc))
        dlg.add_response("ok", "OK")
        dlg.present(self)

    # --------------------------------------------------------------- actions

    def apply(self, profile_id: str, variant: str) -> None:
        if self.busy:
            return
        previous = applier.current()
        label = profiles.get(profile_id).label
        self.set_busy(True, f"Applying {label}…")
        next(c for c in self.cards if c.profile.id == profile_id).set_working(True)

        def done(res, exc):
            self.set_busy(False)
            if exc:
                self.error(f"Could not apply {label}", exc)
                return
            logout_hints = (applier.SETUP_LOGOUT_HINT, applier.MENU_LOGOUT_HINT,
                            applier.MENU_UPDATE_HINT)
            if res.needs_logout:
                hint = next((w for w in res.warnings if w in logout_hints),
                            "Log out and back in once to activate the new Shell extensions.")
                self.banner.set_title(hint)
                self.banner.set_revealed(True)
            for w in res.warnings:
                if w not in logout_hints:  # already shown in the banner
                    self.toast(w, 8)
            self.ask_keep(label, previous)

        self._run(lambda: self._applier().apply(profile_id, variant), done)

    def ask_keep(self, label: str, previous: dict | None) -> None:
        dlg = Adw.AlertDialog(heading=f"Keep {label}?")
        dlg.add_response("revert", "Revert")
        dlg.add_response("keep", "Keep this look")
        dlg.set_response_appearance("keep", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("keep")
        dlg.set_close_response("keep")
        state = {"left": REVERT_SECONDS, "answered": False}

        def body():
            dlg.set_body(f"Reverting to the previous look in {state['left']} seconds.\n"
                         "Restart open apps to see the theme everywhere.")

        def tick():
            if state["answered"]:
                return False
            state["left"] -= 1
            if state["left"] <= 0:
                state["answered"] = True
                dlg.force_close()
                self.revert(previous)
                return False
            body()
            return True

        def on_response(_d, response):
            if state["answered"]:
                return
            state["answered"] = True
            if response == "revert":
                self.revert(previous)
            else:
                self.toast(f"{label} applied")

        body()
        dlg.connect("response", on_response)
        GLib.timeout_add_seconds(1, tick)
        dlg.present(self)

    def revert(self, previous: dict | None) -> None:
        self.set_busy(True, "Reverting…")

        def done(_res, exc):
            self.set_busy(False)
            if exc:
                self.error("Could not revert", exc)
            else:
                self.toast("Reverted to previous look")

        self._run(lambda: self._applier().revert_last(previous), done)

    def restore(self) -> None:
        if self.busy:
            return
        self.set_busy(True, "Restoring your original layout…")

        def done(_res, exc):
            self.set_busy(False)
            if exc:
                self.error("Could not restore", exc)
            else:
                self.toast("Original layout restored")

        self._run(lambda: self._applier().restore_original(), done)

    def fetch_all(self) -> None:
        if self.busy:
            return
        self.set_busy(True, "Downloading all looks…")

        def done(_res, exc):
            self.set_busy(False)
            if exc:
                self.error("Download failed", exc)
            else:
                self.toast("All looks downloaded. Switching now works offline.")

        self._run(lambda: assets.fetch_all(self.progress), done)

    def install_libraries(self) -> None:
        if self.busy:
            return
        self.set_busy(True, "Installing system libraries (enter your password in the dialog)…")

        def done(missing, exc):
            self.set_busy(False)
            if exc:
                self.error("Could not install the system libraries", exc)
            elif missing:
                self.toast("System libraries installed. Log out and back in once to use them.", 8)
                self.banner.set_title("Log out and back in once to load the new system libraries.")
                self.banner.set_revealed(True)
            else:
                self.toast("All system libraries are already installed.")

        self._run(lambda: self._applier().install_system_libraries(), done)

    def install_quick_switch(self) -> None:
        if self.busy:
            return
        self.set_busy(True, "Adding the quick switch menu…")

        def done(logout, exc):
            self.set_busy(False)
            if exc:
                self.error("Could not add quick switch", exc)
            elif logout:
                self.banner.set_title(
                    "Log out and back in once to show the DeskMorph quick switch menu.")
                self.banner.set_revealed(True)
            else:
                self.toast("Quick switch added to the top bar")

        self._run(lambda: self._applier().install_companion(), done)

    def show_preview(self, profile: profiles.Profile) -> None:
        dlg = Adw.Dialog(title=f"{profile.label} preview", content_width=820, content_height=620)
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for m in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{m}")(18)
        pic = Gtk.Picture.new_for_filename(str(_preview_path(profile.id)))
        pic.set_content_fit(Gtk.ContentFit.CONTAIN)
        pic.set_vexpand(True)
        box.append(pic)
        note = Gtk.Label(wrap=True, xalign=0, label=(
            f"{profile.description}\nScreenshot of this look. Colours and icons come from the "
            "open-source themes listed under About."))
        note.add_css_class("dim-label")
        box.append(note)
        btn = Gtk.Button(label=f"Apply {profile.label}", halign=Gtk.Align.END)
        btn.add_css_class("suggested-action")
        card = next(c for c in self.cards if c.profile is profile)

        def go(*_):
            dlg.close()
            self.apply(profile.id, card.variant_id())

        btn.connect("clicked", go)
        box.append(btn)
        tv.set_content(box)
        dlg.set_child(tv)
        dlg.present(self)

    def show_doctor(self) -> None:
        # The checks talk to D-Bus and run commands: keep them off the UI thread.
        def done(rows, exc):
            if exc:
                self.error("System check failed", exc)
            else:
                self._show_doctor_rows(rows)

        self._run(doctor.run, done)

    def _show_doctor_rows(self, rows) -> None:
        dlg = Adw.Dialog(title="System check", content_width=720, content_height=560)
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup()
        icons = {doctor.OK: "emblem-ok-symbolic", doctor.WARN: "dialog-warning-symbolic",
                 doctor.FAIL: "dialog-error-symbolic"}
        for status, check, detail in rows:
            r = Adw.ActionRow(title=GLib.markup_escape_text(check),
                              subtitle=GLib.markup_escape_text(detail))
            r.add_prefix(Gtk.Image.new_from_icon_name(icons[status]))
            group.add(r)
        page.add(group)
        tv.set_content(page)
        dlg.set_child(tv)
        dlg.present(self)


class DeskMorphApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.win: MainWindow | None = None
        self.connect("activate", self.on_activate)

        for name, cb in (("fetch-all", lambda *_: self.win.fetch_all()),
                         ("doctor", lambda *_: self.win.show_doctor()),
                         ("quick-switch", lambda *_: self.win.install_quick_switch()),
                         ("install-libs", lambda *_: self.win.install_libraries()),
                         ("about", self.on_about)):
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", cb)
            self.add_action(a)

        st = applier.settings()
        gtk4 = Gio.SimpleAction.new_stateful(
            "gtk4-override", None, GLib.Variant.new_boolean(st.get("gtk4_override", True)))
        gtk4.connect("change-state", self.on_gtk4_toggle)
        self.add_action(gtk4)

    def on_activate(self, *_):
        if not self.win:
            provider = Gtk.CssProvider()
            provider.load_from_string(
                ".card { padding: 0; }\n"
                ".card.dm-active { outline: 3px solid @accent_bg_color; outline-offset: 2px; }\n"
                ".dm-status { padding: 10px 18px; background-color: alpha(@accent_bg_color, 0.15);"
                " border-top: 1px solid alpha(@accent_bg_color, 0.4); font-weight: bold; }\n")
            gi.require_version("Gdk", "4.0")
            from gi.repository import Gdk

            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(), provider,
                # above ~/.config/gtk-4.0 (USER priority): the applied theme
                # must not be able to hide DeskMorph's own highlights
                Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
            self.win = MainWindow(self)
        self.win.present()

    def on_gtk4_toggle(self, action, value):
        action.set_state(value)
        st = applier.settings()
        st["gtk4_override"] = value.get_boolean()
        applier.save_settings(st)
        self.win.toast("libadwaita theming " + ("on" if value.get_boolean() else
                       "off. Applies on next switch."))

    def on_about(self, *_):
        about = Adw.AboutDialog(
            application_name=APP_NAME,
            application_icon=APP_ID,
            version=VERSION,
            developer_name="DeskMorph contributors",
            license_type=Gtk.License.GPL_3_0,
            comments=("Switch the whole GNOME desktop look and layout with one click.\n\n"
                      "DeskMorph is not affiliated with Apple, Microsoft or Canonical. "
                      "Looks are built from open-source community themes."),
        )
        about.set_website("https://github.com/Tahrik-OSS/deskmorph")
        about.set_issue_url("https://github.com/Tahrik-OSS/deskmorph/issues")
        about.add_link("Buy Me a Coffee", "https://www.buymeacoffee.com/tahrikstudio")
        try:
            manifest = assets.load_manifest()
            credits = [f"{a.title} ({a.license}) {a.homepage}".strip()
                       for a in manifest.values() if a.homepage]
            about.add_credit_section("Themes and artwork", credits)
        except Exception:
            pass
        about.present(self.win)


def run_gui(argv: list[str]) -> int:
    app = DeskMorphApp()
    return app.run([sys.argv[0], *argv])


def _log_out() -> None:
    """Ask GNOME to log out (it shows its own confirmation dialog)."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        bus.call("org.gnome.SessionManager", "/org/gnome/SessionManager",
                 "org.gnome.SessionManager", "Logout", GLib.Variant("(u)", (0,)),
                 None, Gio.DBusCallFlags.NONE, -1, None, None)
    except GLib.Error as exc:
        print(f"DeskMorph: could not log out: {exc.message}", file=sys.stderr)
