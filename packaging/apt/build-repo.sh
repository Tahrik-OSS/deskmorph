#!/bin/sh
# Build a signed, static apt repository from a folder of .deb files.
#
#   packaging/apt/build-repo.sh DEB_DIR SITE_DIR
#
# DEB_DIR   folder with deskmorph_*_all.deb files (all versions to publish)
# SITE_DIR  output folder for GitHub Pages; the repository goes to SITE_DIR/apt
#
# Signing uses the default secret key in the current GnuPG home. Set
# APT_SIGNING_KEY_ID to pick a key, and APT_SIGNING_PASSPHRASE if the key has a
# passphrase. Needs apt-ftparchive (package apt-utils) and gpg.
set -eu

DEBS="$(cd "$1" && pwd)"
SITE="$2"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$SITE/apt"
SUITE=stable
COMPONENT=main
# Everything is Architecture: all. List the common architectures so apt finds an
# index for each and does not print "repository doesn't support architecture".
ARCHES="amd64 arm64 armhf i386 ppc64el riscv64"

ls "$DEBS"/*.deb >/dev/null 2>&1 || { echo "no .deb files in $DEBS" >&2; exit 1; }

rm -rf "$REPO"
mkdir -p "$REPO/pool/$COMPONENT/d/deskmorph"
cp "$DEBS"/*.deb "$REPO/pool/$COMPONENT/d/deskmorph/"

cd "$REPO"
for arch in $ARCHES; do
  dir="dists/$SUITE/$COMPONENT/binary-$arch"
  mkdir -p "$dir"
  apt-ftparchive --arch "$arch" packages "pool/$COMPONENT" > "$dir/Packages"
  gzip -9nk "$dir/Packages"
  xz -9k "$dir/Packages"
done

apt-ftparchive \
  -o APT::FTPArchive::Release::Origin="DeskMorph" \
  -o APT::FTPArchive::Release::Label="DeskMorph" \
  -o APT::FTPArchive::Release::Suite="$SUITE" \
  -o APT::FTPArchive::Release::Codename="$SUITE" \
  -o APT::FTPArchive::Release::Components="$COMPONENT" \
  -o APT::FTPArchive::Release::Architectures="$ARCHES" \
  -o APT::FTPArchive::Release::Description="DeskMorph packages for Debian and Ubuntu" \
  release "dists/$SUITE" > "dists/$SUITE/Release.tmp"
mv "dists/$SUITE/Release.tmp" "dists/$SUITE/Release"

set -- --batch --yes --digest-algo SHA512
[ -n "${APT_SIGNING_KEY_ID:-}" ] && set -- "$@" --local-user "$APT_SIGNING_KEY_ID"
PASSFILE=""
if [ -n "${APT_SIGNING_PASSPHRASE:-}" ]; then
  PASSFILE="$(mktemp)"
  trap 'rm -f "$PASSFILE"' EXIT
  printf '%s' "$APT_SIGNING_PASSPHRASE" > "$PASSFILE"
  set -- "$@" --pinentry-mode loopback --passphrase-file "$PASSFILE"
fi
gpg "$@" --clearsign -o "dists/$SUITE/InRelease" "dists/$SUITE/Release"
gpg "$@" --detach-sign --armor -o "dists/$SUITE/Release.gpg" "dists/$SUITE/Release"
[ -n "$PASSFILE" ] && rm -f "$PASSFILE"

# Public key, binary (for Signed-By) and armored.
set --
[ -n "${APT_SIGNING_KEY_ID:-}" ] && set -- "$APT_SIGNING_KEY_ID"
gpg --batch --yes --export -o "$REPO/deskmorph.gpg" "$@"
gpg --batch --yes --export --armor -o "$REPO/deskmorph.asc" "$@"
cp "$HERE/deskmorph.sources" "$REPO/deskmorph.sources"
cp "$HERE/index.html" "$REPO/index.html"
[ -f "$SITE/index.html" ] || cp "$HERE/redirect.html" "$SITE/index.html"
touch "$SITE/.nojekyll"

echo "apt repository written to $REPO"
