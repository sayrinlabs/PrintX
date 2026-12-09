# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""System font discovery. Pillow needs a font file; we index installed fonts by family and style."""
from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path

from PIL import ImageFont

PREFERRED = ["Arial", "Segoe UI", "Helvetica", "DejaVu Sans", "Liberation Sans", "Noto Sans", "FreeSans"]

_index: dict | None = None      # {family: {(bold, italic): path}}
_lock = threading.Lock()
_cache: dict = {}


def _font_dirs() -> list:
    home = Path.home()
    if sys.platform.startswith("win"):
        local = Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local"))
        return [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", local / "Microsoft/Windows/Fonts"]
    if sys.platform == "darwin":
        return [Path("/System/Library/Fonts"), Path("/Library/Fonts"), home / "Library/Fonts"]
    return [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), home / ".fonts", home / ".local/share/fonts"]


def _scan() -> dict:
    idx: dict = {}
    for base in _font_dirs():
        if not base.exists():
            continue
        for root, _, files in os.walk(base):
            for fn in files:
                if not fn.lower().endswith((".ttf", ".otf", ".ttc")):
                    continue
                path = os.path.join(root, fn)
                try:
                    fam, style = ImageFont.truetype(path, 12).getname()
                except Exception:
                    continue
                s = style.lower()
                key = ("bold" in s or "black" in s or "heavy" in s, "italic" in s or "oblique" in s)
                if any(w in s for w in ("light", "thin", "condensed", "narrow", "semi", "medium", "extra")) and \
                        s not in ("bold", "italic", "bold italic", "regular", "oblique", "bold oblique"):
                    continue          # keep only the four base styles per family
                idx.setdefault(fam, {}).setdefault(key, path)
    return idx


def index() -> dict:
    global _index
    with _lock:
        if _index is None:
            _index = _scan()
        return _index


def families() -> list:
    return sorted(index().keys(), key=str.lower)


def default_family() -> str:
    idx = index()
    for name in PREFERRED:
        if name in idx:
            return name
    fams = families()
    return fams[0] if fams else ""


def load(family: str, bold: bool, italic: bool, px: float):
    """Return a PIL font of the requested size (pixels). Falls back to Pillow's built-in font."""
    px = max(4, int(round(px)))
    key = (family, bold, italic, px)
    f = _cache.get(key)
    if f is not None:
        return f
    idx = index()
    styles = idx.get(family) or idx.get(default_family()) or {}
    path = (styles.get((bold, italic)) or styles.get((bold, False)) or styles.get((False, italic))
            or styles.get((False, False)) or (next(iter(styles.values())) if styles else None))
    try:
        f = ImageFont.truetype(path, px) if path else ImageFont.load_default(size=px)
    except Exception:
        f = ImageFont.load_default(size=px)
    if len(_cache) > 400:
        _cache.clear()
    _cache[key] = f
    return f
