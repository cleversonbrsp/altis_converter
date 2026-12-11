#!/usr/bin/env bash
# Monta o .deb a partir de dist/altis-converter (gerado pelo PyInstaller).
# Uso: packaging/build-deb.sh <versão>
set -euo pipefail

VERSION="${1:?uso: build-deb.sh <versao>}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
PKG="$STAGE/pkg"

test -x "$ROOT/dist/altis-converter/altis-converter"
install -d "$PKG/DEBIAN" "$PKG/opt/altis-converter" "$PKG/usr/bin" \
  "$PKG/usr/share/applications" "$PKG/usr/share/icons/hicolor/256x256/apps"
cp -a "$ROOT/dist/altis-converter/." "$PKG/opt/altis-converter/"
ln -s /opt/altis-converter/altis-converter "$PKG/usr/bin/altis-converter"
install -m644 "$ROOT/packaging/debian/altis-converter.desktop" "$PKG/usr/share/applications/"
install -m644 "$ROOT/assets/icon.png" "$PKG/usr/share/icons/hicolor/256x256/apps/altis-converter.png"
sed "s/__APP_VERSION__/$VERSION/" "$ROOT/packaging/debian/control.template" > "$PKG/DEBIAN/control"
chmod -R u+rwX,go+rX,go-w "$PKG"

mkdir -p "$ROOT/packaging/Output"
dpkg-deb --build --root-owner-group "$PKG" "$ROOT/packaging/Output/altis-converter_${VERSION}_amd64.deb"
