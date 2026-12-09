# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Render a Label to a PIL image. The editor preview and the printer use exactly this code (WYSIWYG)."""
from __future__ import annotations

import base64
import io
import re

from PIL import Image, ImageChops, ImageDraw, ImageOps

from . import fonts
from .model import Element, Label

MAX_PIXELS = 40_000_000
_VAR = re.compile(r"\{\{\s*([\w.\-]+)\s*\}\}")


def mm2px(mm: float, dpi: int) -> int:
    return max(1, int(round(mm * dpi / 25.4)))


def substitute(text: str, variables: dict | None) -> str:
    if not variables:
        return text
    return _VAR.sub(lambda m: str(variables.get(m.group(1), m.group(0))), text)


def find_variables(label: Label) -> list:
    """Variable names ({{name}}) used in the label, in order of first appearance."""
    seen: list = []
    for e in label.elements:
        for s in (e.text, e.data):
            for m in _VAR.finditer(s or ""):
                if m.group(1) not in seen:
                    seen.append(m.group(1))
    return seen


# ------------------------------------------------------------------ element renderers
def _wrap(draw, text: str, font, max_w: int) -> list:
    lines: list = []
    for para in text.split("\n"):
        words, cur = para.split(" "), ""
        for word in words:
            trial = word if not cur else cur + " " + word
            if draw.textlength(trial, font=font) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


def _text(el: Element, w: int, h: int, dpi: int, text: str) -> Image.Image:
    bg, fg = (0, 255) if el.invert else (255, 0)
    img = Image.new("L", (w, h), bg)
    d = ImageDraw.Draw(img)
    fam = el.font or fonts.default_family()
    size = max(4.0, el.size * dpi / 72)
    while True:
        font = fonts.load(fam, el.bold, el.italic, size)
        lines = _wrap(d, text, font, w)
        asc, desc = font.getmetrics()
        lh = (asc + desc) * 1.05
        fits = len(lines) * lh <= h and all(d.textlength(s, font=font) <= w for s in lines)
        if fits or not el.fit or size <= 5:
            break
        size -= max(0.5, size * 0.03)
    total = len(lines) * lh
    y = {"top": 0, "middle": (h - total) / 2, "bottom": h - total}.get(el.valign, 0)
    for s in lines:
        tw = d.textlength(s, font=font)
        x = {"left": 0, "center": (w - tw) / 2, "right": w - tw}.get(el.align, 0)
        d.text((x, y), s, fill=fg, font=font)
        y += lh
    return img


def _qr(el: Element, w: int, h: int, data: str) -> Image.Image:
    import qrcode
    from qrcode.constants import ERROR_CORRECT_H, ERROR_CORRECT_L, ERROR_CORRECT_M, ERROR_CORRECT_Q
    img = Image.new("L", (w, h), 255)
    if not data:
        return img
    qr = qrcode.QRCode(error_correction={"L": ERROR_CORRECT_L, "M": ERROR_CORRECT_M, "Q": ERROR_CORRECT_Q,
                                         "H": ERROR_CORRECT_H}.get(el.ecc, ERROR_CORRECT_M), border=0)
    qr.add_data(data)
    qr.make(fit=True)
    m = qr.get_matrix()
    n = len(m)
    side = min(w, h)
    mod = max(1, side // n)
    size = mod * n
    if mod == 1 and size > side:                    # too dense for this box: scale instead of cropping
        mod, size = 1, n
    q = Image.new("L", (size, size), 255)
    px = q.load()
    for y, row in enumerate(m):
        for x, v in enumerate(row):
            if v:
                for dy in range(mod):
                    for dx in range(mod):
                        px[x * mod + dx, y * mod + dy] = 0
    if size > side:
        q = q.resize((side, side), Image.NEAREST)
        size = side
    img.paste(q, ((w - size) // 2, (h - size) // 2))
    return img


def _barcode(el: Element, w: int, h: int, dpi: int, data: str) -> Image.Image:
    import barcode as bc
    img = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(img)
    try:
        if not data:
            raise ValueError("empty")
        cls = bc.get_barcode_class(el.code)
        modules = cls(data).build()[0]
    except Exception:                               # invalid data for this symbology: draw a warning box
        d.rectangle((0, 0, w - 1, h - 1), outline=0)
        d.line((0, 0, w - 1, h - 1), fill=0)
        d.line((0, h - 1, w - 1, 0), fill=0)
        return img
    n = len(modules)
    mod = max(1, w // n)
    bw = mod * n
    x0 = (w - bw) // 2
    txt_h = 0
    font = None
    if el.show_text:
        font = fonts.load(el.font or fonts.default_family(), False, False, max(6.0, min(h * 0.22, 7 * dpi / 72)))
        asc, desc = font.getmetrics()
        txt_h = min(asc + desc + 2, h // 2)
    bar_h = h - txt_h
    for i, ch in enumerate(modules):
        if ch == "1":
            d.rectangle((x0 + i * mod, 0, x0 + (i + 1) * mod - 1, bar_h - 1), fill=0)
    if font:
        tw = d.textlength(data, font=font)
        d.text(((w - tw) / 2, bar_h + 1), data, fill=0, font=font)
    return img


def _image(el: Element, w: int, h: int) -> Image.Image:
    img = Image.new("L", (w, h), 255)
    if not el.image_b64:
        d = ImageDraw.Draw(img)
        d.rectangle((0, 0, w - 1, h - 1), outline=0)
        return img
    try:
        src = Image.open(io.BytesIO(base64.b64decode(el.image_b64)))
        if src.width * src.height > MAX_PIXELS:          # refuse decompression bombs
            raise ValueError("image too large")
        if src.mode in ("RGBA", "LA", "P"):
            rgba = src.convert("RGBA")
            flat = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            flat.alpha_composite(rgba)
            src = flat
        src = ImageOps.contain(src.convert("L"), (w, h), Image.LANCZOS)
        src = src.convert("1" if el.dither else "L")
        if not el.dither:
            src = src.point(lambda p: 255 if p >= 128 else 0)
        img.paste(src.convert("L"), ((w - src.width) // 2, (h - src.height) // 2))
    except Exception:
        pass
    return img


def _shape(el: Element, w: int, h: int, dpi: int) -> Image.Image:
    img = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(img)
    t = mm2px(el.stroke, dpi)
    if el.type == "line":
        if w >= h:
            y0 = (h - t) // 2
            d.rectangle((0, y0, w - 1, y0 + t - 1), fill=0)
        else:
            x0 = (w - t) // 2
            d.rectangle((x0, 0, x0 + t - 1, h - 1), fill=0)
    elif el.fill:
        d.rectangle((0, 0, w - 1, h - 1), fill=0)
    else:
        for i in range(t):
            d.rectangle((i, i, w - 1 - i, h - 1 - i), outline=0)
    return img


def render_element(el: Element, dpi: int, variables: dict | None = None) -> Image.Image:
    """Render one element to an 'L' image of its final (rotated) bounding box."""
    bw, bh = mm2px(el.w, dpi), mm2px(el.h, dpi)
    w, h = (bh, bw) if el.rotation in (90, 270) else (bw, bh)    # draw upright, then rotate
    if el.type == "text":
        img = _text(el, w, h, dpi, substitute(el.text, variables))
    elif el.type == "qr":
        img = _qr(el, w, h, substitute(el.data, variables))
    elif el.type == "barcode":
        img = _barcode(el, w, h, dpi, substitute(el.data, variables))
    elif el.type == "image":
        img = _image(el, w, h)
    else:
        img = _shape(el, w, h, dpi)
    if el.rotation:
        img = img.rotate(-el.rotation, expand=True)              # PIL rotates counter-clockwise
    return img


def render_label(label: Label, dpi: int | None = None, variables: dict | None = None) -> Image.Image:
    """Render the whole label as an 'L' image (0 = ink, 255 = paper)."""
    dpi = dpi or label.dpi
    canvas = Image.new("L", (mm2px(label.width, dpi), mm2px(label.height, dpi)), 255)
    for el in label.elements:
        img = render_element(el, dpi, variables)
        x, y = int(round(el.x * dpi / 25.4)), int(round(el.y * dpi / 25.4))
        box = (x, y, x + img.width, y + img.height)
        # clip to canvas
        cx0, cy0 = max(0, -x), max(0, -y)
        cx1, cy1 = min(img.width, canvas.width - x), min(img.height, canvas.height - y)
        if cx1 <= cx0 or cy1 <= cy0:
            continue
        img = img.crop((cx0, cy0, cx1, cy1))
        box = (x + cx0, y + cy0, x + cx1, y + cy1)
        if el.type == "text" and el.invert:
            canvas.paste(img, box[:2])
        else:
            canvas.paste(ImageChops.darker(canvas.crop(box), img), box[:2])
    return canvas
