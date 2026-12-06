# Changelog

All notable changes to DeskMorph are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- One-time setup: the first switch downloads the Shell extensions of every look and installs
  the system libraries of every look in a single password prompt. After one logout, switching
  looks needs no dialog, password or logout. The banner has a **Log Out** button, and the menu
  has **Install system libraries** to retry a declined install.
- DeskMorph Classic Menus, a bundled GNOME Shell extension with cascading submenus: a
  single-column Start menu with banner for Classic 98, a two-column Start menu with user
  header and "All Programs" for Luna, and Applications, Places and System menus for Human.
  The previous menus stay in use until GNOME Shell has loaded the extension after one logout.
- Desktop icons in every look through Desktop Icons NG: home folder and Recycle Bin in
  Luna and Classic 98, Recycle Bin in Redmond 11, drives in Cupertino and Human.

### Changed

- The look cards and the README now show real screenshots of each look instead of
  drawn sketches.

### Fixed

- Title bars of libadwaita apps with a sidebar, such as Files, were misaligned in Luna,
  Classic 98 and Human: the content pane title bar sat lower than the sidebar title bar
  with a light strip above it. The title bar is now painted on the whole top bar.
- DeskMorph Classic Menus now close when you click outside the menu.
- Title bar contrast: Human title bar buttons in GTK 3 apps such as GNOME Terminal had white
  icons on light buttons. Human now uses brown buttons with white icons on active windows and
  tan buttons with dark icons on inactive ones, the same in GTK 3 and GTK 4 apps. Inactive
  title bars in Human are no longer faded, Luna and Classic 98 inactive title bars are darker,
  and disabled title bar buttons in Luna, Classic 98 and Human stay readable.
- The password was asked again by `pkexec` when a PackageKit install failed; `pkexec` is now
  only used when PackageKit is not installed.
- Desktop icons: the GnomeDesktop 3 library that Desktop Icons NG needs is now installed on
  demand (gir1.2-gnomedesktop-3.0).
- Title bars of X11 (XWayland) windows now follow the new look right away. Mutter's
  frames helper is restarted after every switch, revert and restore.
- Luna and Classic 98: libadwaita window buttons match the look, Luna inactive title bars
  are pale blue, and title bar contents of inactive windows are no longer faded.
- Luna and Classic 98 showed two Start buttons after the logout that loaded DeskMorph
  Classic Menus. The extension now turns off the menus it replaces (ArcMenu, or the
  Applications and Places menus in Human) when it starts.

## [0.1.0] - 2026-12-05

### Added

- One-click switching of the whole GNOME desktop: GTK and Shell theme, icons, cursor, fonts,
  wallpaper, sounds, panels, taskbar, dock and start menu.
- Five looks: Cupertino (light/dark), Redmond 11 (light/dark), Luna, Classic 98 and Human.
- Write-once snapshot of the original desktop, restored from the app, with
  `deskmorph restore` or with Super+Shift+R.
- "Keep this look?" dialog that reverts automatically after 15 seconds.
- Pinned, SHA-256 verified downloads and an offline cache (`deskmorph fetch --all`).
- Automatic install of the start menu library through PackageKit.
- libadwaita GUI, command-line interface and a quick-switch menu for the top bar.
- Debian package and Flatpak manifest.

[Unreleased]: https://github.com/Tahrik-OSS/deskmorph/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Tahrik-OSS/deskmorph/releases/tag/v0.1.0
