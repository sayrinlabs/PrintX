#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
# macOS disk image with the usual "drag PrintX to Applications" window. Run on a Mac after:
#   pyinstaller --noconfirm printx.spec
set -euo pipefail
cd "$(dirname "$0")/../.."
VER=$(python3 tools/version.py)
APP="dist/Sayrin PrintX.app"
[ -d "$APP" ] || { echo "missing $APP - run: pyinstaller --noconfirm printx.spec"; exit 1; }
STAGE=dist/dmg
rm -rf "$STAGE"; mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
cp LICENSE NOTICE "$STAGE/"
OUT="dist/PrintX-$VER-macOS.dmg"
rm -f "$OUT"
hdiutil create -volname "Sayrin PrintX $VER" -srcfolder "$STAGE" -ov -format UDZO "$OUT"
echo "built $OUT"
