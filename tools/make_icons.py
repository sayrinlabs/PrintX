# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Create icon.ico (Windows) and icon.icns (macOS) from printx/assets/icon.png.
Change the logo by replacing icon.png (square, 512x512 or larger, transparent background) and running:
    python tools/make_icons.py
"""
from pathlib import Path

from PIL import Image

assets = Path(__file__).resolve().parent.parent / "printx" / "assets"
src = Image.open(assets / "icon.png").convert("RGBA")
if src.width != src.height:
    side = max(src.size)
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.paste(src, ((side - src.width) // 2, (side - src.height) // 2))
    src = sq
big = src.resize((1024, 1024), Image.LANCZOS) if src.width < 1024 else src
big.save(assets / "icon.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
big.save(assets / "icon.icns")
print("icon.ico and icon.icns written to", assets)
