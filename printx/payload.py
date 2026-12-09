# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Loads documents sent by other programs (e.g. Nexus) or saved by PrintX.

Accepted JSON:
  * a saved label ({"format": "printx-label", ...}) or {"label": {...}, "rows": [...], "auto_print": true}
  * {"images": ["<base64 PNG>", ...], "dpi": 300}   ready-made label pictures (one label per picture)
"""
from __future__ import annotations

import base64
import io
import json
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from .core.model import MAX_IMAGE_B64, Element, Label, LabelFileError, clean_rows, read_json_file

MAX_PIXELS = 40_000_000          # refuse "decompression bomb" images


@dataclass
class Document:
    label: Label
    extra_labels: list = field(default_factory=list)     # more imported labels (images payload)
    auto_print: bool = False


def label_from_image(png: bytes, dpi: int = 300, name: str = "Imported") -> Label:
    try:
        im = Image.open(io.BytesIO(png))
    except Exception:
        raise LabelFileError("an image in the file could not be read") from None
    if im.width * im.height > MAX_PIXELS or im.width < 1 or im.height < 1:
        raise LabelFileError("an image in the file is too large")
    lab = Label(name=name, width=round(im.width * 25.4 / dpi, 2), height=round(im.height * 25.4 / dpi, 2),
                dpi=dpi if dpi in (203, 300, 600) else 300)
    e = Element(type="image", x=0, y=0, w=lab.width, h=lab.height, dither=True,
                image_b64=base64.b64encode(png).decode())
    lab.elements = [e]
    return lab


def load_document(path) -> Document:
    data = read_json_file(path)
    if "images" in data:
        imgs = data["images"]
        if not isinstance(imgs, list) or not all(isinstance(b, str) and len(b) <= MAX_IMAGE_B64 for b in imgs):
            raise LabelFileError("invalid images list")
        try:
            dpi = int(data.get("dpi", 300))
        except (TypeError, ValueError):
            dpi = 300
        labels = []
        for i, b in enumerate(imgs[:200]):
            try:
                raw = base64.b64decode(b, validate=False)
            except Exception:
                raise LabelFileError("an image in the file is not valid base64") from None
            labels.append(label_from_image(raw, dpi, f"Imported {i + 1}"))
        if not labels:
            raise ValueError("payload has no images")
        return Document(labels[0], labels[1:], bool(data.get("auto_print")))
    lab = Label.from_dict(data)
    if "rows" in data:
        lab.rows = clean_rows(data["rows"])
    return Document(lab, [], bool(data.get("auto_print")))
