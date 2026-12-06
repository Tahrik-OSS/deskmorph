# Contributing to DeskMorph

Thank you for helping make DeskMorph, the one-click GNOME desktop theme and layout switcher,
better. Bug reports, new looks, layout fixes for other GNOME versions, documentation and
screenshots are all welcome.

DeskMorph is maintained by [Tahrik Studio](https://github.com/Tahrik-OSS). Everyone taking
part is expected to follow the [code of conduct](CODE_OF_CONDUCT.md).

## Ways to help

- **Report a bug.** Open a [bug report](https://github.com/Tahrik-OSS/deskmorph/issues/new/choose)
  and include the output of `deskmorph doctor`.
- **Suggest a look or feature.** Use the feature request template. Explain which desktop
  inspires it and which open-source themes could build it.
- **Test on your distribution.** Reports from Ubuntu, Fedora, Arch, openSUSE and other GNOME
  45+ systems help a lot.
- **Improve the docs or share screenshots** of DeskMorph in action.

## Development setup

You need a GNOME 45+ desktop with Python 3.11+, PyGObject, GTK 4, libadwaita 1.5+ and
`dconf`. On Debian or Ubuntu:

```sh
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 dconf-cli
git clone https://github.com/Tahrik-OSS/deskmorph.git
cd deskmorph
python3 -m deskmorph                 # run the GUI from the source tree
```

Run the checks before every pull request:

```sh
python3 -m unittest discover -s tests
ruff check .                         # pip install ruff, or pipx run ruff check .
```

Tests never touch your real desktop: dconf and GNOME Shell are replaced by in-memory fakes.
Manual testing does change your desktop; restore it at any time with `deskmorph restore`
or Super+Shift+R.

## Project layout

| Path | Contents |
|---|---|
| `deskmorph/` | Application code: GUI (`app.py`), CLI (`__main__.py`), apply and restore logic (`applier.py`, `backup.py`), downloads (`assets.py`), Shell extensions (`extensions.py`) |
| `deskmorph/profiles.py` | Definition of every look: themes, icons, fonts, extensions, layout |
| `data/manifest.json` | Pinned upstream downloads with SHA-256 checksums |
| `data/dconf/<gnome-major>/` | Generated layout settings per look |
| `data/shell/`, `data/gtk4/` | DeskMorph's Shell and libadwaita styling per look |
| `tools/gen_layouts.py` | Generates the layout `.ini` files |
| `data/previews/` | Screenshots of each look (1366×768), taken in a nested GNOME Shell with neutral user data |
| `packaging/` | Debian package, apt repository scripts (`packaging/apt/`), local Flatpak manifest and the Flathub manifest with submission notes (`packaging/flathub/`) |
| `tests/` | Unit tests |

## Adding or changing a look

1. Add or edit the profile in `deskmorph/profiles.py`.
2. Pin every new download in `data/manifest.json` with its exact release or commit and its
   SHA-256. Only open-source assets with a clear license are accepted; never add original
   Apple, Microsoft or Canonical artwork.
3. Edit the layout in `tools/gen_layouts.py`, then run `python3 tools/gen_layouts.py`.
   Do not edit the generated `.ini` files by hand.
4. Put Shell styling in `data/shell/<look>.css` and libadwaita styling in
   `data/gtk4/<look>.css`.
5. Add the asset and its license to the Credits table in `README.md`.
6. Apply the look, check every panel, menu and app you can, then run `deskmorph restore`
   and make sure your desktop is back exactly as before.

## Pull requests

- Keep each pull request focused on one change.
- Describe what changed and how you tested it. Screenshots help for visual changes.
- Add or update tests when you change logic.
- Make sure the tests and `ruff check .` pass. CI runs both, validates the desktop and
  AppStream files and builds the `.deb`.
- Write commit messages in the imperative mood, for example "Fix Luna tray height".
- By contributing, you agree that your work is licensed under the
  [GPL-3.0-or-later](LICENSE).

## Stay in touch

Follow project news and more open-source Linux software on
[OpenSourceFeed](https://opensourcefeed.org).
