#!/usr/bin/env bash
# Sayrin PrintX offline install for the current user (no internet, no root).  Remove: ./install.sh --remove
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.local/share/sayrin-printx"
APPS="$HOME/.local/share/applications"
if [ "${1:-}" = "--remove" ]; then
  rm -rf "$DEST" "$APPS/sayrin-printx.desktop" "$HOME/.local/bin/printx"; echo "Sayrin PrintX removed."; exit 0
fi
mkdir -p "$DEST" "$APPS" "$HOME/.local/bin"
rm -rf "$DEST.new" && cp -a "$SRC" "$DEST.new" && rm -rf "$DEST" && mv "$DEST.new" "$DEST"   # replaces an older version
ln -sf "$DEST/printx.sh" "$HOME/.local/bin/printx"
if [ "$(uname)" = "Linux" ]; then
cat > "$APPS/sayrin-printx.desktop" <<EOD
[Desktop Entry]
Type=Application
Name=Sayrin PrintX
Comment=Label editor and Bluetooth label printer manager
Exec=$DEST/printx.sh %f
Icon=$DEST/app/printx/assets/icon.png
Categories=Office;Graphics;
Terminal=false
EOD
fi
echo "Sayrin PrintX installed. Start it from the applications menu or with: printx"
