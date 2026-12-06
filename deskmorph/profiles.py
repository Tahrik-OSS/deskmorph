"""The five desktop looks.

Labels are neutral on purpose (trademark-safe). Each look defines:
- assets: ids from data/manifest.json
- extensions: Shell extensions that make up the layout
- layout: data/dconf/<gnome-major>/<layout>.ini (extension settings)
- settings: dconf keys -> GVariant text, per variant
- gtk4: where the libadwaita override CSS comes from

Placeholders inside values: {backgrounds} {state} {icons} {themes}
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .extensions import USER_THEME

# moves the clock to the right of the top bar, hides Activities
JUST_PERFECTION = "just-perfection-desktop@just-perfection"

# icons on the desktop (home folder, trash, drives)
DESKTOP_ICONS = "ding@rastersoft.com"

# DeskMorph's own cascading menus (bundled, not downloaded). Each look that
# uses it names a style and the extensions it replaces; those stay in use
# until GNOME Shell has loaded the menu (after the next login).
CLASSIC_MENU = "deskmorph-menu@deskmorph.github.io"
ARCMENU = "arcmenu@arcmenu.com"
APPS_MENU = "apps-menu@gnome-shell-extensions.gcampax.github.com"
PLACES_MENU = "places-menu@gnome-shell-extensions.gcampax.github.com"

# Extensions that only polish a look. If one cannot be installed (the user
# declines GNOME's dialog, no network), the look is applied without it.
OPTIONAL_EXTENSIONS = {JUST_PERFECTION, DESKTOP_ICONS}

IFACE = "/org/gnome/desktop/interface/"
WM = "/org/gnome/desktop/wm/preferences/"
BG = "/org/gnome/desktop/background/"
SS = "/org/gnome/desktop/screensaver/"
SOUND = "/org/gnome/desktop/sound/"
USER_THEME_NAME = "/org/gnome/shell/extensions/user-theme/name"

BTN_LEFT = "'close,minimize,maximize:'"
BTN_RIGHT = "':minimize,maximize,close'"


@dataclass
class Variant:
    id: str
    label: str
    settings: dict[str, str]
    gtk4: str | None  # "theme:<Name>" | "bundled:<file.css>" | None


@dataclass
class Profile:
    id: str
    label: str
    inspired_by: str
    description: str
    assets: list[str]
    extensions: list[str]
    layout: str
    variants: list[Variant]
    base: dict[str, str] = field(default_factory=dict)
    # DeskMorph Classic Menus style ("win98", "xp", "gnome2") and the
    # extensions it takes over from once it is loaded
    classic_menu: str | None = None
    menu_replaces: list[str] = field(default_factory=list)

    def variant(self, vid: str | None) -> Variant:
        if vid is None:
            return self.variants[0]
        for v in self.variants:
            if v.id == vid:
                return v
        raise KeyError(f"{self.id} has no variant '{vid}'")

    def settings_for(self, vid: str | None) -> dict[str, str]:
        return {**self.base, **self.variant(vid).settings}


def _wallpaper(light: str, dark: str | None = None) -> dict[str, str]:
    return {
        BG + "picture-uri": f"'file://{{backgrounds}}/{light}'",
        BG + "picture-uri-dark": f"'file://{{backgrounds}}/{dark or light}'",
        BG + "picture-options": "'zoom'",
        SS + "picture-uri": f"'file://{{backgrounds}}/{light}'",
    }


PROFILES: list[Profile] = [
    Profile(
        id="cupertino",
        label="Cupertino",
        inspired_by="macOS",
        description="Global menu bar on top, centered dock at the bottom, window buttons on the left.",
        assets=["whitesur-gtk", "whitesur-icons", "whitesur-cursors",
                "whitesur-wallpaper-light", "whitesur-wallpaper-dark", "inter-font"],
        extensions=[USER_THEME, "dash-to-dock@micxgx.gmail.com", "blur-my-shell@aunetx",
                    "globalmenu@ShiroOSL.github.io", JUST_PERFECTION, DESKTOP_ICONS],
        layout="cupertino",
        base={
            IFACE + "cursor-theme": "'WhiteSur-cursors'",
            IFACE + "font-name": "'Inter 10'",
            IFACE + "document-font-name": "'Inter 11'",
            IFACE + "enable-hot-corners": "true",
            WM + "button-layout": BTN_LEFT,
            WM + "titlebar-font": "'Inter Bold 10'",
            **_wallpaper("cupertino-light.jpg", "cupertino-dark.jpg"),
        },
        variants=[
            Variant("light", "Light", {
                IFACE + "gtk-theme": "'WhiteSur-Light'",
                IFACE + "icon-theme": "'WhiteSur'",
                IFACE + "color-scheme": "'prefer-light'",
                USER_THEME_NAME: "'WhiteSur-Light'",
            }, "theme:WhiteSur-Light"),
            Variant("dark", "Dark", {
                IFACE + "gtk-theme": "'WhiteSur-Dark'",
                IFACE + "icon-theme": "'WhiteSur-dark'",
                IFACE + "color-scheme": "'prefer-dark'",
                USER_THEME_NAME: "'WhiteSur-Dark'",
            }, "theme:WhiteSur-Dark"),
        ],
    ),
    Profile(
        id="redmond11",
        label="Redmond 11",
        inspired_by="Windows 11",
        description="Centered taskbar with start menu, tray and clock on the right.",
        assets=["fluent-gtk", "win11-icons", "fluent-cursors", "deskmorph-art"],
        extensions=[USER_THEME, "dash-to-panel@jderose9.github.com", "arcmenu@arcmenu.com",
                    DESKTOP_ICONS],
        layout="redmond11",
        base={
            IFACE + "font-name": "'Noto Sans 10'",
            IFACE + "document-font-name": "'Noto Sans 11'",
            IFACE + "enable-hot-corners": "false",
            WM + "button-layout": BTN_RIGHT,
            WM + "titlebar-font": "'Noto Sans 10'",
            **_wallpaper("redmond11-light.svg", "redmond11-dark.svg"),
        },
        variants=[
            Variant("light", "Light", {
                IFACE + "gtk-theme": "'Fluent-Light'",
                IFACE + "icon-theme": "'Win11'",
                IFACE + "cursor-theme": "'Fluent-cursors'",
                IFACE + "color-scheme": "'prefer-light'",
                USER_THEME_NAME: "'Fluent-Light'",
            }, "theme:Fluent-Light"),
            Variant("dark", "Dark", {
                IFACE + "gtk-theme": "'Fluent-Dark'",
                IFACE + "icon-theme": "'Win11-dark'",
                IFACE + "cursor-theme": "'Fluent-dark-cursors'",
                IFACE + "color-scheme": "'prefer-dark'",
                USER_THEME_NAME: "'Fluent-Dark'",
            }, "theme:Fluent-Dark"),
        ],
    ),
    Profile(
        id="luna",
        label="Luna",
        inspired_by="Windows XP",
        description="Blue taskbar with a green start button, window titles on the taskbar.",
        assets=["xp-gtk", "xp-icons", "dmz-cursors", "deskmorph-art"],
        extensions=[USER_THEME, "dash-to-panel@jderose9.github.com", "arcmenu@arcmenu.com",
                    DESKTOP_ICONS],
        layout="luna",
        classic_menu="xp",
        menu_replaces=[ARCMENU],
        base={
            IFACE + "gtk-theme": "'Windows XP Luna'",
            IFACE + "icon-theme": "'Windows XP'",
            IFACE + "cursor-theme": "'DMZ-White'",
            IFACE + "color-scheme": "'default'",
            IFACE + "font-name": "'Liberation Sans 9'",
            IFACE + "document-font-name": "'Liberation Sans 10'",
            IFACE + "enable-hot-corners": "false",
            WM + "button-layout": BTN_RIGHT,
            WM + "titlebar-font": "'Liberation Sans Bold 10'",
            USER_THEME_NAME: "'Windows XP Luna'",
            **_wallpaper("luna.svg"),
        },
        variants=[Variant("default", "Default", {}, "bundled:luna.css")],
    ),
    Profile(
        id="classic98",
        label="Classic 98",
        inspired_by="Windows 98",
        description="Grey taskbar, classic Start menu, teal desktop and retro sounds.",
        assets=["chicago95", "deskmorph-art"],
        extensions=[USER_THEME, "dash-to-panel@jderose9.github.com", "arcmenu@arcmenu.com",
                    DESKTOP_ICONS],
        layout="classic98",
        classic_menu="win98",
        menu_replaces=[ARCMENU],
        base={
            IFACE + "gtk-theme": "'Chicago95'",
            IFACE + "icon-theme": "'Chicago95'",
            IFACE + "cursor-theme": "'Chicago95 Standard Cursors'",
            IFACE + "color-scheme": "'default'",
            IFACE + "font-name": "'DejaVu Sans 9'",
            IFACE + "document-font-name": "'DejaVu Sans 9'",
            IFACE + "enable-hot-corners": "false",
            WM + "button-layout": BTN_RIGHT,
            WM + "titlebar-font": "'DejaVu Sans Bold 9'",
            USER_THEME_NAME: "'Chicago95'",
            BG + "picture-uri": "''",
            BG + "picture-uri-dark": "''",
            BG + "picture-options": "'none'",
            BG + "primary-color": "'#008080'",
            BG + "color-shading-type": "'solid'",
            SS + "picture-uri": "''",
            SS + "primary-color": "'#008080'",
            SOUND + "theme-name": "'Chicago95'",
            SOUND + "event-sounds": "true",
        },
        variants=[Variant("default", "Default", {}, "bundled:classic98.css")],
    ),
    Profile(
        id="human",
        label="Human",
        inspired_by="Ubuntu 8.04 to 9.10 (GNOME 2)",
        description="GNOME 2 style: Applications and Places menus on top, window list at the bottom.",
        assets=["human-classic", "gnome-colors-common", "gnome-human-icons", "dmz-cursors",
                "deskmorph-art"],
        extensions=[USER_THEME,
                    "apps-menu@gnome-shell-extensions.gcampax.github.com",
                    "places-menu@gnome-shell-extensions.gcampax.github.com",
                    # bottom window list; Dash to Panel instead of the window-list
                    # extension because its colours can be fully restyled
                    "dash-to-panel@jderose9.github.com",
                    JUST_PERFECTION, DESKTOP_ICONS],
        layout="human",
        classic_menu="gnome2",
        menu_replaces=[APPS_MENU, PLACES_MENU],
        base={
            IFACE + "gtk-theme": "'Human-Classic'",
            IFACE + "icon-theme": "'gnome-human'",
            IFACE + "cursor-theme": "'DMZ-White'",
            IFACE + "color-scheme": "'default'",
            IFACE + "font-name": "'DejaVu Sans 10'",
            IFACE + "document-font-name": "'DejaVu Sans 10'",
            IFACE + "enable-hot-corners": "false",
            WM + "button-layout": BTN_RIGHT,
            WM + "titlebar-font": "'DejaVu Sans Bold 10'",
            USER_THEME_NAME: "'Human-Classic'",
            **_wallpaper("human.svg"),
        },
        variants=[Variant("default", "Default", {}, "theme:Human-Classic")],
    ),
]

BY_ID = {p.id: p for p in PROFILES}


def get(profile_id: str) -> Profile:
    try:
        return BY_ID[profile_id]
    except KeyError:
        raise KeyError(f"Unknown look '{profile_id}'. Known: {', '.join(BY_ID)}") from None


def managed_keys() -> list[str]:
    """Every loose dconf key any look writes. Restored from the snapshot on undo."""
    keys: list[str] = []
    for p in PROFILES:
        for v in p.variants:
            for k in p.settings_for(v.id):
                if k not in keys:
                    keys.append(k)
    for k in ("/org/gnome/shell/enabled-extensions",
              "/org/gnome/shell/disabled-extensions",
              "/org/gnome/shell/disable-user-extensions"):
        keys.append(k)
    return keys


# Whole extension settings directories DeskMorph rewrites per look.
def all_extensions() -> list[str]:
    """Every extension any look can use, including classic-menu fallbacks."""
    seen: list[str] = []
    for p in PROFILES:
        for uuid in p.extensions + ([CLASSIC_MENU] if p.classic_menu else []):
            if uuid not in seen:
                seen.append(uuid)
    return seen


MANAGED_DIRS = [
    "/org/gnome/shell/extensions/ding/",
    "/org/gnome/shell/extensions/deskmorph-menu/",
    "/org/gnome/shell/extensions/dash-to-dock/",
    "/org/gnome/shell/extensions/dash-to-panel/",
    "/org/gnome/shell/extensions/arcmenu/",
    "/org/gnome/shell/extensions/blur-my-shell/",
    "/org/gnome/shell/extensions/window-list/",
    "/org/gnome/shell/extensions/apps-menu/",
    "/org/gnome/shell/extensions/places-menu/",
    "/org/gnome/shell/extensions/globalmenu/",
    "/org/gnome/shell/extensions/just-perfection/",
]
