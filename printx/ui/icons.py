# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Small vector icons for the alignment toolbar, drawn with QPainter so they follow the theme colour."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

S = 22


def _bars(kind: str):
    """Rectangles (x, y, w, h) in a 22x22 box plus an optional axis line (x0, y0, x1, y1)."""
    if kind == "left":
        return [(5, 5, 11, 4), (5, 12, 7, 4)], (4, 3, 4, 19)
    if kind == "hcenter":
        return [(4, 5, 14, 4), (7, 12, 8, 4)], (11, 3, 11, 19)
    if kind == "right":
        return [(6, 5, 11, 4), (10, 12, 7, 4)], (18, 3, 18, 19)
    if kind == "top":
        return [(5, 5, 4, 11), (12, 5, 4, 7)], (3, 4, 19, 4)
    if kind == "vmiddle":
        return [(5, 4, 4, 14), (12, 7, 4, 8)], (3, 11, 19, 11)
    if kind == "bottom":
        return [(5, 6, 4, 11), (12, 10, 4, 7)], (3, 18, 19, 18)
    if kind == "dist_h":
        return [(3, 6, 4, 10), (9, 6, 4, 10), (15, 6, 4, 10)], None
    if kind == "dist_v":
        return [(6, 3, 10, 4), (6, 9, 10, 4), (6, 15, 10, 4)], None
    return [], None


def make_icon(kind: str, color: str) -> QIcon:
    pm = QPixmap(S * 2, S * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    c = QColor(color)
    bars, axis = _bars(kind)
    p.setPen(Qt.NoPen)
    p.setBrush(c)
    for x, y, w, h in bars:
        p.drawRoundedRect(QRectF(x, y, w, h), 1.2, 1.2)
    if axis:
        pen = QPen(c, 1.4)
        p.setPen(pen)
        p.drawLine(*axis)
    p.end()
    return QIcon(pm)
