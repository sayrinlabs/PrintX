#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
# Linux AppImage: one file, download - make executable - run. Run after:
#   pyinstaller --noconfirm printx.spec
set -euo pipefail
cd "$(dirname "$0")/../.."
VER=$(python3 tools/version.py)
[ -x dist/PrintX/PrintX ] || { echo "missing dist/PrintX - run: pyinstaller --noconfirm printx.spec"; exit 1; }
APPDIR=dist/PrintX.AppDir
rm -rf "$APPDIR"; mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/icons/hicolor/512x512/apps"
cp -R dist/PrintX/. "$APPDIR/usr/bin/"
cp installer/linux/printx.desktop "$APPDIR/sayrin-printx.desktop"
cp printx/assets/icon.png "$APPDIR/sayrin-printx.png"
cp printx/assets/icon.png "$APPDIR/usr/share/icons/hicolor/512x512/apps/sayrin-printx.png"
cat > "$APPDIR/AppRun" <<'EOS'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/PrintX" "$@"
EOS
chmod +x "$APPDIR/AppRun"
TOOL=dist/appimagetool
if [ ! -x "$TOOL" ]; then
  curl -sSL -o "$TOOL" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$TOOL"
fi
OUT="dist/Sayrin_PrintX-$VER-x86_64.AppImage"
ARCH=x86_64 "$TOOL" --appimage-extract-and-run --no-appstream "$APPDIR" "$OUT"
cp installer/linux/install.sh dist/install-printx-linux.sh
echo "built $OUT"
