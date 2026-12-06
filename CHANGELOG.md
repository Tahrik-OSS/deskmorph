# Changelog

All notable changes to DeskMorph are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Signed apt repository for Debian and Ubuntu at <https://tahrik-oss.github.io/deskmorph/apt>,
  rebuilt from the GitHub releases after every release. See the README for the install
  commands.

## [0.1.4] - 2026-12-06

### Fixed

- Flatpak: applying Luna, Classic 98 or Human failed with "GNOME Shell's stock theme
  (/usr/share/gnome-shell/gnome-shell-theme.gresource) is missing". Inside the sandbox the
  host's files are under `/run/host`, and the app now looks there.
- Flatpak: extensions installed system-wide on the host (for example from Debian packages)
  are now detected, so they are not downloaded a second time.
- The preview dialog no longer calls the screenshots "layout sketches".

## [0.1.3] - 2026-12-06

### Fixed

- Flatpak: switching looks failed with "The name … was not provided by any .service files"
  when a download took a while. GNOME's extension helper service quits when idle, and the
  app kept calling the helper that had quit. Calls now always go to the service name, which
  starts the helper again when needed.

### Changed

- The Flatpak now uses the GNOME 51 runtime. GNOME 48 is end-of-life on Flathub.

## [0.1.2] - 2026-12-06

### Added

- Buy Me a Coffee links in the README, the About dialog and the AppStream data.
- AppStream branding colours for software centres.

### Fixed

- Flatpak: theme install scripts now see the host's GNOME Shell version, so Redmond 11 gets
  the Shell styles for the running GNOME release instead of older ones.
- Flatpak: the **Log Out** button now works (access to the GNOME session manager).
- README: the classic menus support GNOME 48 and 49; older releases use ArcMenu or the
  standard Applications and Places menus.

## [0.1.1] - 2026-12-06

### Changed

- The app ID is now `io.github.Tahrik_OSS.DeskMorph`, matching the GitHub organisation that
  hosts the project, as Flathub requires. The Debian package name stays `deskmorph`.
  Upgrading the package or re-running `install.sh` removes the files of the old ID
  (`io.github.deskmorph.DeskMorph`). Your saved original desktop and settings are kept.

## [0.1.0] - 2026-12-06

First public release.

### Added

- One-click switching of the whole GNOME desktop: GTK and Shell theme, icons, cursor, fonts,
  wallpaper, sounds, panels, taskbar, dock, start menu and desktop icons.
- Five looks: Cupertino (light/dark), Redmond 11 (light/dark), Luna, Classic 98 and Human.
- DeskMorph Classic Menus, a bundled GNOME Shell extension with cascading submenus: a
  single-column Start menu with banner for Classic 98, a two-column Start menu with user
  header and "All Programs" for Luna, and Applications, Places and System menus for Human.
- Matching title bars for GTK 3, GTK 4/libadwaita and X11 (XWayland) windows in every look,
  including readable inactive and disabled states.
- Desktop icons in every look through Desktop Icons NG.
- One-time setup: the first switch downloads the Shell extensions of every look and installs
  the needed system libraries with a single password prompt. After one logout, switching
  looks needs no dialog, password or logout.
- Write-once snapshot of the original desktop, restored from the app, with
  `deskmorph restore` or with Super+Shift+R.
- "Keep this look?" dialog that reverts automatically after 15 seconds.
- Pinned, SHA-256 verified downloads and an offline cache (`deskmorph fetch --all`).
- libadwaita GUI with screenshot previews of every look, a command-line interface and a
  quick-switch menu for the top bar.
- Debian package and Flatpak manifest.

[Unreleased]: https://github.com/Tahrik-OSS/deskmorph/compare/v0.1.4...HEAD
[0.1.4]: https://github.com/Tahrik-OSS/deskmorph/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/Tahrik-OSS/deskmorph/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/Tahrik-OSS/deskmorph/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/Tahrik-OSS/deskmorph/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/Tahrik-OSS/deskmorph/releases/tag/v0.1.0
