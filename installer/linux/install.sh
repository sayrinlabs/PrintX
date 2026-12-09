#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
# Quick install of the AppImage for the current user (adds a menu entry; no root needed).
#   ./install-printx-linux.sh Sayrin_PrintX-x.y.z-x86_64.AppImage        (uninstall: --remove)
set -euo pipefail
BIN="$HOME/.local/bin"; APPS="$HOME/.local/share/applications"; ICONS="$HOME/.local/share/icons/hicolor/512x512/apps"
if [ "${1:-}" = "--remove" ]; then
  rm -f "$BIN/PrintX.AppImage" "$APPS/sayrin-printx.desktop" "$ICONS/sayrin-printx.png"
  echo "Sayrin PrintX removed."; exit 0
fi
SRC="${1:-$(ls -t "$(dirname "$0")"/Sayrin_PrintX-*-x86_64.AppImage 2>/dev/null | head -1)}"
[ -f "$SRC" ] || { echo "usage: $0 Sayrin_PrintX-x.y.z-x86_64.AppImage"; exit 1; }
mkdir -p "$BIN" "$APPS" "$ICONS"
install -m 755 "$SRC" "$BIN/PrintX.AppImage"            # a new version simply replaces the old file
"$BIN/PrintX.AppImage" --appimage-extract sayrin-printx.png >/dev/null 2>&1 || true
[ -f squashfs-root/sayrin-printx.png ] && mv squashfs-root/sayrin-printx.png "$ICONS/" && rm -rf squashfs-root
cat > "$APPS/sayrin-printx.desktop" <<EOD
[Desktop Entry]
Type=Application
Name=Sayrin PrintX
Comment=Label editor and Bluetooth label printer manager
Exec=$BIN/PrintX.AppImage %f
Icon=sayrin-printx
Categories=Office;Graphics;
Terminal=false
EOD
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" >/dev/null 2>&1 || true
echo "Sayrin PrintX installed - find it in your applications menu."
