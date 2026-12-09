# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Label document model. All geometry is in millimetres so a label is resolution independent."""
from __future__ import annotations

import json
import math
import uuid
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

ELEMENT_TYPES = ("text", "qr", "barcode", "image", "rect", "line")

# Safety limits: a .printx file is plain data (JSON) and is never executed, but a damaged or
# hostile file must not be able to freeze or crash the app.
MAX_FILE_BYTES = 25_000_000
MAX_ELEMENTS = 500
MAX_TEXT = 5_000
MAX_IMAGE_B64 = 16_000_000
MAX_ROWS = 10_000
MAX_COLS = 50
MAX_GUIDES = 200


class LabelFileError(ValueError):
    """The file is not a valid / safe PrintX label."""


def _num(v, lo: float, hi: float, default: float) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(f):
        return default
    return min(max(f, lo), hi)


def _str(v, limit: int = MAX_TEXT) -> str:
    return (v if isinstance(v, str) else "" if v is None else str(v))[:limit]


def _bool(v, default: bool) -> bool:
    return v if isinstance(v, bool) else bool(v) if isinstance(v, (int, float)) else default


def read_json_file(path) -> dict:
    """Read a JSON file with a size limit; always returns a dict or raises LabelFileError."""
    p = Path(path)
    try:
        if p.stat().st_size > MAX_FILE_BYTES:
            raise LabelFileError(f"file is too large (max {MAX_FILE_BYTES // 1_000_000} MB)")
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except LabelFileError:
        raise
    except (OSError, UnicodeDecodeError, ValueError, RecursionError) as e:
        raise LabelFileError(f"not a valid PrintX file: {e}") from None
    if not isinstance(data, dict):
        raise LabelFileError("not a valid PrintX file")
    return data
BARCODE_TYPES = ("code128", "code39", "ean13", "ean8", "upca")

# (width mm, height mm) - height is the print-head side for 12 mm printers
PRESETS = [(40, 12), (30, 12), (50, 12), (25, 12), (15, 30), (30, 15), (40, 30), (50, 30), (50, 80), (70, 50)]


def _new_id() -> str:
    return uuid.uuid4().hex[:8]


@dataclass
class Element:
    type: str = "text"
    x: float = 2.0
    y: float = 2.0
    w: float = 20.0
    h: float = 8.0
    rotation: int = 0            # 0 / 90 / 180 / 270
    # text
    text: str = ""
    font: str = ""               # family name, "" = default
    size: float = 10.0           # points
    bold: bool = False
    italic: bool = False
    align: str = "left"          # left / center / right
    valign: str = "middle"       # top / middle / bottom
    fit: bool = True             # shrink text to fit the box
    invert: bool = False         # white on black
    # qr / barcode
    data: str = ""
    code: str = "code128"
    show_text: bool = True
    ecc: str = "M"               # L M Q H
    # image
    image_b64: str = ""
    dither: bool = True
    # rect / line
    stroke: float = 0.3          # mm
    fill: bool = False
    id: str = field(default_factory=_new_id)

    @classmethod
    def new(cls, type_: str, label_w: float, label_h: float) -> "Element":
        """Sensible defaults for a new element placed in the middle of a label."""
        e = cls(type=type_)
        if type_ == "text":
            e.text, e.w, e.h = "Text", min(label_w - 4, 24), min(label_h - 2, 8)
        elif type_ == "qr":
            e.data = "https://sayrin.com"
            e.w = e.h = max(5.0, min(label_h - 2, 20))
        elif type_ == "barcode":
            e.data, e.w, e.h = "123456789", min(label_w - 4, 30), min(label_h - 2, 10)
        elif type_ == "image":
            e.w, e.h = min(label_w - 4, 12), min(label_h - 2, 12)
        elif type_ == "rect":
            e.w, e.h = min(label_w - 4, 16), min(label_h - 2, 8)
        elif type_ == "line":
            e.w, e.h = min(label_w - 4, 20), 0.6
        e.x = max(0.0, (label_w - e.w) / 2)
        e.y = max(0.0, (label_h - e.h) / 2)
        return e

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Element":
        if not isinstance(d, dict):
            d = {}
        e, dflt = cls(), cls()
        e.type = d.get("type") if d.get("type") in ELEMENT_TYPES else "text"
        for k, lo, hi in (("x", -400, 800), ("y", -400, 800), ("w", 0.1, 400), ("h", 0.1, 400),
                          ("size", 1, 400), ("stroke", 0.05, 20)):
            setattr(e, k, _num(d.get(k, getattr(dflt, k)), lo, hi, getattr(dflt, k)))
        e.rotation = int(_num(d.get("rotation", 0), -100000, 100000, 0)) % 360 // 90 * 90
        for k in ("text", "data", "font"):
            setattr(e, k, _str(d.get(k, ""), 200 if k == "font" else MAX_TEXT))
        b64 = d.get("image_b64", "")
        e.image_b64 = b64 if isinstance(b64, str) and len(b64) <= MAX_IMAGE_B64 else ""
        for k in ("bold", "italic", "fit", "invert", "show_text", "dither", "fill"):
            setattr(e, k, _bool(d.get(k), getattr(dflt, k)))
        e.align = d.get("align") if d.get("align") in ("left", "center", "right") else "left"
        e.valign = d.get("valign") if d.get("valign") in ("top", "middle", "bottom") else "middle"
        e.code = d.get("code") if d.get("code") in BARCODE_TYPES else "code128"
        e.ecc = d.get("ecc") if d.get("ecc") in ("L", "M", "Q", "H") else "M"
        if isinstance(d.get("id"), str) and 0 < len(d["id"]) <= 40:
            e.id = d["id"]
        return e


@dataclass
class Label:
    name: str = "Untitled"
    width: float = 40.0
    height: float = 12.0
    dpi: int = 300
    elements: list = field(default_factory=list)
    rows: list = field(default_factory=list)      # batch data: list of {variable: value}
    guides: list = field(default_factory=list)    # user guides: [{"o": "v"|"h", "p": mm}]

    def to_dict(self) -> dict:
        return {"format": "printx-label", "version": 1, "name": self.name, "width": self.width,
                "height": self.height, "dpi": self.dpi,
                "elements": [e.to_dict() for e in self.elements], "rows": self.rows, "guides": self.guides}

    @classmethod
    def from_dict(cls, d: dict) -> "Label":
        if not isinstance(d, dict):
            raise LabelFileError("not a valid PrintX label")
        if isinstance(d.get("label"), dict):
            d = d["label"]
        lab = cls(name=_str(d.get("name", "Untitled"), 200) or "Untitled",
                  width=_num(d.get("width", 40), 5, 400, 40), height=_num(d.get("height", 12), 5, 400, 12))
        dpi = int(_num(d.get("dpi", 300), 0, 10000, 300))
        lab.dpi = dpi if dpi in (203, 300, 600) else 300
        els = d.get("elements", [])
        if not isinstance(els, list):
            els = []
        if len(els) > MAX_ELEMENTS:
            raise LabelFileError(f"too many elements (max {MAX_ELEMENTS})")
        lab.elements = [Element.from_dict(e) for e in els if isinstance(e, dict)]
        lab.rows = clean_rows(d.get("rows", []))
        gs = d.get("guides", [])
        lab.guides = [{"o": g["o"], "p": _num(g["p"], -400, 800, 0.0)} for g in (gs if isinstance(gs, list) else [])
                      if isinstance(g, dict) and g.get("o") in ("v", "h") and isinstance(g.get("p"), (int, float))
                      and not isinstance(g.get("p"), bool) and math.isfinite(g["p"])][:MAX_GUIDES]
        return lab

    def dumps(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=1)

    def save(self, path) -> None:
        Path(path).write_text(self.dumps(), encoding="utf-8")

    @classmethod
    def load(cls, path) -> "Label":
        return cls.from_dict(read_json_file(path))


def clean_rows(rows) -> list:
    """Batch rows: list of {str: str}, limited in size."""
    if not isinstance(rows, list):
        return []
    if len(rows) > MAX_ROWS:
        raise LabelFileError(f"too many data rows (max {MAX_ROWS})")
    out = []
    for r in rows:
        if isinstance(r, dict):
            out.append({_str(k, 100): _str(v) for k, v in list(r.items())[:MAX_COLS]})
    return out
