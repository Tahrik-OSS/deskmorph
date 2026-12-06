<div align="center">

<img src="data/io.github.Tahrik_OSS.DeskMorph.svg" width="112" alt="DeskMorph logo">

# DeskMorph: one-click desktop theme and layout switcher for GNOME

**Make your Linux desktop look like macOS, Windows 11, Windows XP, Windows 98 or classic
Ubuntu in one click, then switch back just as fast.**

DeskMorph changes the GTK theme, Shell theme, icons, cursor, fonts, wallpaper, sounds,
panels, taskbar, dock and start menu together. Your original GNOME desktop is saved first
and can be restored at any time.

[![CI](https://github.com/Tahrik-OSS/deskmorph/actions/workflows/ci.yml/badge.svg)](https://github.com/Tahrik-OSS/deskmorph/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/Tahrik-OSS/deskmorph?sort=semver)](https://github.com/Tahrik-OSS/deskmorph/releases)
[![GitHub stars](https://img.shields.io/github/stars/Tahrik-OSS/deskmorph?style=social)](https://github.com/Tahrik-OSS/deskmorph/stargazers)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue.svg)](LICENSE)
![GNOME 45+](https://img.shields.io/badge/GNOME-45%2B-4a86cf?logo=gnome&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)
[![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-ffdd00?logo=buymeacoffee&logoColor=black)](https://www.buymeacoffee.com/tahrikstudio)

[Looks](#desktop-looks) · [Install](#install-deskmorph) · [Usage](#usage) ·
[FAQ](#faq) · [Contributing](CONTRIBUTING.md) · [News on OpenSourceFeed](https://opensourcefeed.org)

A free and open-source project by **[Tahrik Studio](https://github.com/Tahrik-OSS)**.

</div>

---

## Why DeskMorph?

Theming GNOME by hand means installing a GTK theme, an icon pack, a cursor theme, fonts and
four or five Shell extensions, then tuning dozens of settings. Undoing it is even harder.
DeskMorph does all of it in one click, for a complete desktop transformation that you can
reverse at any moment.

- Want a **macOS-style desktop on Linux** with a global menu bar and a dock? Pick Cupertino.
- Moving from Windows and want a **Windows 11-like taskbar and start menu**? Pick Redmond 11.
- Feeling nostalgic for **Windows XP, Windows 98 or GNOME 2-era Ubuntu**? Pick Luna,
  Classic 98 or Human.

## Desktop looks

| | |
|:---:|:---:|
| <img src="data/previews/cupertino.png" width="400" alt="Cupertino: macOS-style GNOME layout with global menu bar and dock"><br>**Cupertino** (light/dark), a macOS-inspired look: global menu bar (File, Edit, View…), centred dock, window buttons on the left. | <img src="data/previews/redmond11.png" width="400" alt="Redmond 11: Windows 11-style GNOME layout with centred taskbar"><br>**Redmond 11** (light/dark), a Windows 11-inspired look: centred taskbar, start menu, tray and clock on the right. |
| <img src="data/previews/luna.png" width="400" alt="Luna: Windows XP-style GNOME layout with blue taskbar"><br>**Luna**, a Windows XP-inspired look: blue taskbar, green start button, window titles on the taskbar. | <img src="data/previews/classic98.png" width="400" alt="Classic 98: Windows 98-style GNOME layout with grey taskbar"><br>**Classic 98**, a Windows 98-inspired look: grey bevelled taskbar, classic Start menu, teal desktop and retro sounds. |
| <img src="data/previews/human.png" width="400" alt="Human: classic Ubuntu GNOME 2 layout with two panels"><br>**Human**, inspired by Ubuntu 8.04–9.10: beige top panel with Applications and Places menus, window list at the bottom. | <img src="data/previews/original.png" width="400" alt="Original GNOME layout"><br>**My Original Layout**: your own desktop, restored exactly as it was before the first switch. |

> [!NOTE]
> DeskMorph is not affiliated with Apple, Microsoft or Canonical. All looks are built from
> open-source community themes (see [Credits](#credits)). No original Apple or Microsoft
> artwork is included or downloaded.

## Features

- **Whole-desktop switching in one click.** GTK 3 and GTK 4/libadwaita apps, GNOME Shell,
  panels, dock, start menu, icons, cursor, fonts, wallpaper and sound theme change together.
- **Your setup is always safe.** DeskMorph saves your original settings once, before the
  first change. Restore them from the app, with `deskmorph restore`, or with
  **Super+Shift+R**.
- **Auto-revert.** After every switch DeskMorph asks "Keep this look?" and goes back on its
  own after 15 seconds if you do not answer.
- **No root needed.** Everything is installed into your home folder. The only system
  packages it may ask for are two small libraries (start menus and desktop icons), in a
  single password prompt.
- **One-time setup.** The first switch prepares every look at once. Log out once, and from
  then on switching looks is instant, with no dialogs.
- **Verified downloads.** Every theme is pinned to an exact upstream release or commit and
  checked with SHA-256. After `deskmorph fetch --all`, switching works offline.
- **GUI and CLI.** A native libadwaita app, a scriptable command-line tool and an optional
  quick-switch menu in the top bar or taskbar.

## Requirements

- GNOME Shell 45 or newer, on Wayland or X11. Layouts are tuned for GNOME 48 (Debian 13).
- Python 3.11+, PyGObject, GTK 4, libadwaita 1.5+ and `dconf`.
- `gir1.2-gmenu-3.0` for the start menus and `gir1.2-gnomedesktop-3.0` for desktop icons.
  The .deb depends on both. Otherwise DeskMorph installs them through PackageKit the first
  time a look needs them.
- The classic cascading menus of Luna, Classic 98 and Human need GNOME 48 or 49. On GNOME 45
  to 47, Luna and Classic 98 use ArcMenu and Human uses the standard Applications and Places
  menus instead.
- Internet access the first time you use each look.

## Install DeskMorph

### Debian and Ubuntu (apt repository)

Add the DeskMorph apt repository once, and new versions arrive with your normal system updates.
It works on Debian 13 and Ubuntu 24.04 or newer.

```sh
sudo curl -fsSLo /usr/share/keyrings/deskmorph.gpg https://tahrik-oss.github.io/deskmorph/apt/deskmorph.gpg
sudo curl -fsSLo /etc/apt/sources.list.d/deskmorph.sources https://tahrik-oss.github.io/deskmorph/apt/deskmorph.sources
sudo apt update
sudo apt install deskmorph
```

To remove the repository later, delete those two files and run `sudo apt update`.

### Debian and Ubuntu (.deb)

Or download the `.deb` from the [latest release](https://github.com/Tahrik-OSS/deskmorph/releases),
then:

```sh
sudo apt install ./deskmorph_*_all.deb
```

Or build the package yourself:

```sh
git clone https://github.com/Tahrik-OSS/deskmorph.git
cd deskmorph
./packaging/build-deb.sh            # writes dist/deskmorph_<version>_all.deb
sudo apt install ./dist/deskmorph_*_all.deb
```

### Per-user install (no root)

```sh
./install.sh                        # installs into ~/.local
```

### Flatpak

```sh
flatpak-builder --user --install build packaging/flatpak/io.github.Tahrik_OSS.DeskMorph.yml
```

The Flatpak needs wide permissions (host dconf, theme, icon and font folders, the Shell
extensions D-Bus API and PackageKit for the start menu library), because changing the host
desktop is the app's whole job.

## Usage

Open **DeskMorph** from the app grid, pick a look and press **Apply**. The first time,
DeskMorph downloads the Shell extensions of every look and may ask once for your password
to install two system libraries. Then log out and back in once (the window has a
**Log Out** button). After that, switching looks needs no password, dialog or logout.

```sh
deskmorph list                      # looks and variants; * marks the active one
deskmorph apply redmond11 --variant dark
deskmorph revert                    # undo the most recent switch
deskmorph restore                   # back to your original desktop
deskmorph fetch --all               # download every look for offline switching
deskmorph doctor                    # check the environment and installation
deskmorph install-quick-switch      # add a look menu to the top bar or taskbar
```

## Your original layout is safe

- Before the **first** switch, DeskMorph saves every setting it may change to
  `~/.local/share/deskmorph/original/`: theme keys, wallpaper, sounds, enabled extensions,
  all Dash to Dock, Dash to Panel, ArcMenu and window-list settings, and `~/.config/gtk-4.0`.
  This snapshot is written once and never overwritten.
- **Restore** puts all of it back exactly.
- Settings DeskMorph does not manage are never touched. Extensions you enabled yourself
  stay enabled.

## How it works

| Part | Mechanism |
|---|---|
| GTK 3 apps, window borders | `org.gnome.desktop.interface gtk-theme` |
| GTK 4 / libadwaita apps | Theme CSS copied into `~/.config/gtk-4.0` (can be turned off in the menu) |
| Top bar, menus, overview | User Themes extension with a generated Shell theme per look: the upstream theme plus DeskMorph's panel and start-menu styling (`data/shell/<look>.css`) |
| Dock, taskbar, start menu, desktop icons | Dash to Dock, Dash to Panel, ArcMenu, Global Menu, Just Perfection, Desktop Icons NG |
| Classic menus | DeskMorph Classic Menus, a bundled Shell extension with real cascading menus: the single-column Start menu of Classic 98, the two-column Start menu of Luna, and the Applications, Places and System menus of Human |
| Icons, cursor, fonts, wallpaper, sounds | GNOME settings via `dconf` |

Shell extensions are downloaded from extensions.gnome.org and unpacked into
`~/.local/share/gnome-shell/extensions`, the extensions of every look in one go, so a single
logout activates all of them. Layout settings live in
`data/dconf/<gnome-major>/<look>.ini` and are generated by `tools/gen_layouts.py`.

Downloads are pinned in `data/manifest.json` and cached in `~/.cache/deskmorph`. Upstream
install scripts run in a private staging folder with `HOME` pointing into it, so they cannot
touch anything else.

## FAQ

**How do I make GNOME look like macOS?**
Install DeskMorph and apply the **Cupertino** look. It sets up a WhiteSur-based theme, a
global menu bar, a centred dock and macOS-style window buttons in one step.

**How do I make Linux look like Windows 11?**
Apply **Redmond 11**. It adds a centred Dash to Panel taskbar, an ArcMenu start menu and the
Fluent theme with matching icons and cursors.

**Can I get the Windows XP or Windows 98 look on Linux?**
Yes. **Luna** recreates the blue XP taskbar with a green start button, and **Classic 98**
the grey bevelled taskbar, Start menu and retro sounds, using open-source clone themes.

**Will DeskMorph break my current GNOME setup?**
No. Your original settings are saved before the first change and restored exactly with one
click, `deskmorph restore` or Super+Shift+R. Each switch also auto-reverts unless you keep it.

**Does it work on Ubuntu, Fedora or Arch?**
DeskMorph targets any GNOME 45+ desktop. It is developed and tested on Debian 13 with
GNOME 48. Reports from other distributions are welcome in
[issues](https://github.com/Tahrik-OSS/deskmorph/issues).

**Do I need root or sudo?**
No. Everything goes into your home folder. GNOME may ask for your password once to install
two small libraries for the start menus and desktop icons. If you cancel, DeskMorph does not
ask again; use **Install system libraries** in the menu when you are ready.

## Known limits

- These are look-alike community themes, not the original operating system artwork.
- Electron apps, and Flatpak apps without theme overrides, may not fully follow the theme.
- The Luna and Classic 98 GTK themes are GTK 3 only; libadwaita apps get matching colours.
- The first switch needs one logout, because GNOME Shell only loads new extensions at login.
- After a new GNOME major release, layout files may need a refresh. `deskmorph doctor` warns
  when the layouts were made for an older version.

## Contributing

Contributions are welcome: new looks, layout fixes for other GNOME versions, translations,
bug reports and screenshots.

- Read the [contributing guide](CONTRIBUTING.md) and the [code of conduct](CODE_OF_CONDUCT.md).
- Report bugs or request a look in [issues](https://github.com/Tahrik-OSS/deskmorph/issues).
- Report security problems privately, as described in [SECURITY.md](SECURITY.md).

```sh
python3 -m deskmorph                # run the GUI from the source tree
python3 -m unittest discover -s tests
ruff check .                        # lint
```

Tests never touch your real desktop: dconf and GNOME Shell are replaced by in-memory fakes.

## Support the project

If DeskMorph made your desktop more fun, please **star the repository**. It helps other
Linux users find it. Sharing a screenshot of your favourite look also helps a lot.

DeskMorph is free and stays free. If you want to support its development, you can
[buy Tahrik Studio a coffee](https://www.buymeacoffee.com/tahrikstudio).

<a href="https://www.buymeacoffee.com/tahrikstudio"><img src="https://img.shields.io/badge/Buy%20me%20a%20coffee-support-ffdd00?logo=buymeacoffee&logoColor=black" alt="Buy me a coffee"></a>

## Credits

| Asset | License | Source |
|---|---|---|
| WhiteSur GTK theme, icons, cursors, wallpapers | MIT / GPL-3.0 | vinceliuice |
| Fluent GTK theme and cursors | GPL-3.0 | vinceliuice |
| Win11 icon theme | GPL-3.0 | yeyushengfan258 |
| Windows XP GTK theme and icons | GPL-3.0 | B00merang Project |
| Chicago95 | GPL-3.0 / MIT | grassmunk |
| GNOME-Colors Human icons, DMZ cursors, Inter font | GPL-2.0 / CC-BY-SA / OFL | Debian packages |
| Human-Classic theme, wallpapers, start icons | GPL-3.0 / CC0 | DeskMorph |
| Preview screenshots | Contain the themes, icons and wallpapers above under their own licences | DeskMorph |

Thanks to the authors of Dash to Dock, Dash to Panel, ArcMenu, Blur my Shell, Global Menu,
Just Perfection, Desktop Icons NG and the GNOME Shell extensions project.

## About

DeskMorph is developed and maintained by **[Tahrik Studio](https://github.com/Tahrik-OSS)**.
For open-source news, Linux desktop guides and more free software like this, visit
**[OpenSourceFeed](https://opensourcefeed.org)**.

DeskMorph is free software, licensed under the
[GNU General Public License v3.0 or later](LICENSE).
