# Submitting DeskMorph to Flathub

## Steps

1. Install the tools (once):

   ```sh
   sudo apt install flatpak flatpak-builder
   flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
   flatpak install --user -y flathub org.flatpak.Builder org.gnome.Platform//51 org.gnome.Sdk//51
   ```

2. Build, install and lint the Flathub manifest locally:

   ```sh
   cd packaging/flathub
   flatpak run org.flatpak.Builder --force-clean --sandbox --user --install \
     --install-deps-from=flathub --ccache --mirror-screenshots-url=https://dl.flathub.org/media/ \
     --repo=repo builddir io.github.Tahrik_OSS.DeskMorph.yml
   flatpak run --command=flatpak-builder-lint org.flatpak.Builder manifest io.github.Tahrik_OSS.DeskMorph.yml
   flatpak run --command=flatpak-builder-lint org.flatpak.Builder repo repo
   flatpak run io.github.Tahrik_OSS.DeskMorph
   ```

   Test at least one switch, the **Log Out** banner button and a restore.

3. Fork <https://github.com/flathub/flathub> with the **Tahrik-OSS** GitHub account (or an
   account that can verify the organisation). Uncheck "Copy the master branch only".

4. Create a branch from `new-pr`, add `io.github.Tahrik_OSS.DeskMorph.yml` from this folder at
   the root, commit and push.

5. Open a pull request against the `new-pr` branch (not `master`), titled
   `Add io.github.Tahrik_OSS.DeskMorph`, and use the description below.

6. After the PR is merged, log in to <https://flathub.org> with GitHub and verify the app
   under the developer settings. Flathub checks access to the `Tahrik-OSS` organisation.

For every new release, update `tag` and `commit` in the manifest in the Flathub repository.

## Pull request description

DeskMorph is a GNOME app that switches the whole desktop look and layout in one click:
GTK and Shell theme, icons, cursor, fonts, wallpaper, panels, taskbar, dock and start menu.
It saves the user's original settings first and can restore them at any time.

- Homepage: https://github.com/Tahrik-OSS/deskmorph
- License: GPL-3.0-or-later
- I am the upstream developer (Tahrik Studio).

### Why the app needs these permissions

Changing the host desktop is the app's only job, so it needs more access than a typical app.
Everything it writes stays in the user's home folder. It never uses `flatpak-spawn --host`.

| Permission | Reason |
|---|---|
| `--talk-name=ca.desrt.dconf`, `--filesystem=xdg-run/dconf`, `--filesystem=~/.config/dconf:ro`, `--env=DCONF_USER_CONFIG_DIR=.config/dconf` | Read and write the host's GNOME settings (theme, fonts, panels, extension settings) and take the snapshot used to restore the original desktop. |
| `--talk-name=org.gnome.Shell.Extensions` | Enable, disable and query the GNOME Shell extensions each look uses (Dash to Panel, ArcMenu, Dash to Dock and others). |
| `--filesystem=xdg-data/gnome-shell/extensions:create` | Install those extensions, and DeskMorph's own menu extension, for the current user. |
| `--filesystem=xdg-data/themes:create`, `xdg-data/icons:create`, `xdg-data/sounds:create`, `xdg-data/fonts:create`, `xdg-data/backgrounds:create` | Install the theme, icon, cursor, sound, font and wallpaper files of each look where GNOME looks for them. |
| `--filesystem=xdg-config/gtk-4.0:create` | Install the libadwaita colour override that makes GTK 4 apps follow the look. The user can turn it off. |
| `--filesystem=xdg-data/deskmorph:create` | Keep the snapshot of the original desktop outside the sandbox, so restoring works even after the app is reinstalled. |
| `--system-talk-name=org.freedesktop.PackageKit`, `--filesystem=host-os:ro` | DeskMorph's menu extension and Desktop Icons NG run inside the host's GNOME Shell and need two host libraries (GMenu and GnomeDesktop typelibs). The app checks for them under `/run/host` and, only if they are missing and the user agrees, asks PackageKit to install them. |
| `--talk-name=org.gnome.SessionManager` | The "Log Out" button shown after the one-time setup, because GNOME Shell loads new extensions only at login. |
| `--share=network` | Download the community themes and extensions. Each download is pinned and checked with SHA-256. |

### Notes

- The `dconf` module provides the `dconf` command used to dump and load the settings snapshot.
- Theme installs run upstream `install.sh` scripts inside the sandbox with `HOME` pointed at a
  staging folder; no host commands are run.
