#!/bin/sh
# Install DeskMorph for the current user (no root needed).
#   ./install.sh            install into ~/.local
#   ./install.sh --uninstall remove the app (your original layout snapshot is kept)
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
PREFIX="${PREFIX:-$HOME/.local}"
LIB="$PREFIX/lib/deskmorph"
APP_ID=io.github.Tahrik_OSS.DeskMorph
OLD_APP_ID=io.github.deskmorph.DeskMorph   # app ID of 0.1.0

remove_old_id() {
  rm -f "$PREFIX/share/applications/$OLD_APP_ID.desktop" \
    "$PREFIX/share/icons/hicolor/scalable/apps/$OLD_APP_ID.svg" \
    "$PREFIX/share/metainfo/$OLD_APP_ID.metainfo.xml"
}

if [ "${1:-}" = "--uninstall" ]; then
  rm -rf "$LIB" "$PREFIX/bin/deskmorph" \
    "$PREFIX/share/applications/$APP_ID.desktop" \
    "$PREFIX/share/icons/hicolor/scalable/apps/$APP_ID.svg" \
    "$PREFIX/share/metainfo/$APP_ID.metainfo.xml"
  remove_old_id
  echo "DeskMorph removed. Run 'deskmorph restore' first if you want your original look back."
  exit 0
fi

for dep in python3 dconf; do
  command -v "$dep" >/dev/null || { echo "Missing dependency: $dep" >&2; exit 1; }
done
python3 -c 'import gi; gi.require_version("Gtk","4.0"); gi.require_version("Adw","1")' 2>/dev/null || {
  echo "Missing GTK 4 / libadwaita Python bindings. On Debian: sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1" >&2
  exit 1
}

rm -rf "$LIB"
remove_old_id
mkdir -p "$LIB" "$PREFIX/bin" "$PREFIX/share/applications" \
  "$PREFIX/share/icons/hicolor/scalable/apps" "$PREFIX/share/metainfo"
cp -r "$SRC/deskmorph" "$SRC/data" "$LIB/"
find "$LIB" -name __pycache__ -prune -exec rm -rf {} +
install -m 755 "$SRC/bin/deskmorph" "$PREFIX/bin/deskmorph"
install -m 644 "$SRC/data/$APP_ID.desktop" "$PREFIX/share/applications/"
install -m 644 "$SRC/data/$APP_ID.svg" "$PREFIX/share/icons/hicolor/scalable/apps/"
install -m 644 "$SRC/data/$APP_ID.metainfo.xml" "$PREFIX/share/metainfo/"
command -v update-desktop-database >/dev/null && update-desktop-database -q "$PREFIX/share/applications" || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$PREFIX/share/icons/hicolor" || true

echo "DeskMorph installed. Start it from the app grid or run: deskmorph"
case ":$PATH:" in *":$PREFIX/bin:"*) ;; *) echo "Note: add $PREFIX/bin to your PATH for the 'deskmorph' command.";; esac
