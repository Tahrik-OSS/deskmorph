#!/bin/sh
# Build deskmorph_<version>_all.deb with plain dpkg-deb (no debhelper needed).
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import deskmorph; print(deskmorph.VERSION)' "$ROOT")"
OUT="${1:-$ROOT/dist}"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
APP_ID=io.github.Tahrik_OSS.DeskMorph

mkdir -p "$STAGE/DEBIAN" "$STAGE/usr/share/deskmorph" "$STAGE/usr/bin" \
  "$STAGE/usr/share/applications" "$STAGE/usr/share/icons/hicolor/scalable/apps" \
  "$STAGE/usr/share/metainfo" "$STAGE/usr/share/doc/deskmorph"
sed "s/@VERSION@/$VERSION/" "$ROOT/packaging/debian/control" > "$STAGE/DEBIAN/control"
cp -r "$ROOT/deskmorph" "$ROOT/data" "$STAGE/usr/share/deskmorph/"
find "$STAGE" -name __pycache__ -prune -exec rm -rf {} +
install -m 755 "$ROOT/bin/deskmorph" "$STAGE/usr/bin/deskmorph"
install -m 644 "$ROOT/data/$APP_ID.desktop" "$STAGE/usr/share/applications/"
install -m 644 "$ROOT/data/$APP_ID.svg" "$STAGE/usr/share/icons/hicolor/scalable/apps/"
install -m 644 "$ROOT/data/$APP_ID.metainfo.xml" "$STAGE/usr/share/metainfo/"
install -m 644 "$ROOT/README.md" "$STAGE/usr/share/doc/deskmorph/README.md"
cat > "$STAGE/usr/share/doc/deskmorph/copyright" <<COPY
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: DeskMorph

Files: *
Copyright: Tahrik Studio and DeskMorph contributors
License: GPL-3+
 On Debian systems the full license is in /usr/share/common-licenses/GPL-3.
COPY
find "$STAGE/usr" -type d -exec chmod 755 {} +
find "$STAGE/usr" -type f ! -path '*/usr/bin/*' -exec chmod 644 {} +
mkdir -p "$OUT"
dpkg-deb --root-owner-group --build "$STAGE" "$OUT/deskmorph_${VERSION}_all.deb"
