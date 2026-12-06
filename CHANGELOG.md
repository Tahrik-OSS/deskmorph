# Changelog

All notable changes to DeskMorph are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Desktop icons in every look through Desktop Icons NG: home folder and Recycle Bin in
  Luna and Classic 98, Recycle Bin in Redmond 11, drives in Cupertino and Human.

### Fixed

- Title bars of X11 (XWayland) windows now follow the new look right away. Mutter's
  frames helper is restarted after every switch, revert and restore.
- Luna and Classic 98: libadwaita window buttons match the look, Luna inactive title bars
  are pale blue, and title bar contents of inactive windows are no longer faded.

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
