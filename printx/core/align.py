# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Alignment, distribution and snapping maths (pure functions, no GUI)."""
from __future__ import annotations

ALIGN_KINDS = ("left", "hcenter", "right", "top", "vmiddle", "bottom")


def bbox(elements) -> tuple:
    """(x0, y0, x1, y1) around the elements."""
    return (min(e.x for e in elements), min(e.y for e in elements),
            max(e.x + e.w for e in elements), max(e.y + e.h for e in elements))


def align(elements, kind: str, bounds: tuple) -> None:
    """Align each element to `bounds` = (x0, y0, x1, y1) (the label, or the selection box)."""
    x0, y0, x1, y1 = bounds
    for e in elements:
        if kind == "left":
            e.x = x0
        elif kind == "hcenter":
            e.x = (x0 + x1) / 2 - e.w / 2
        elif kind == "right":
            e.x = x1 - e.w
        elif kind == "top":
            e.y = y0
        elif kind == "vmiddle":
            e.y = (y0 + y1) / 2 - e.h / 2
        elif kind == "bottom":
            e.y = y1 - e.h
        else:
            raise ValueError(kind)
        e.x, e.y = round(e.x, 3), round(e.y, 3)


def distribute(elements, axis: str) -> None:
    """Equal gaps between elements along 'h' or 'v'. The two outermost elements stay where they are."""
    if len(elements) < 3:
        return
    if axis == "h":
        els = sorted(elements, key=lambda e: e.x)
        total = (els[-1].x + els[-1].w) - els[0].x - sum(e.w for e in els)
        gap, pos = total / (len(els) - 1), els[0].x
        for e in els:
            e.x, pos = round(pos, 3), pos + e.w + gap
    else:
        els = sorted(elements, key=lambda e: e.y)
        total = (els[-1].y + els[-1].h) - els[0].y - sum(e.h for e in els)
        gap, pos = total / (len(els) - 1), els[0].y
        for e in els:
            e.y, pos = round(pos, 3), pos + e.h + gap


def snap_1d(anchors, targets, tol: float):
    """Nearest (delta, target) so that some anchor lands on a target within `tol`; None if nothing is close."""
    best = None
    for a in anchors:
        for t in targets:
            d = t - a
            if abs(d) <= tol and (best is None or abs(d) < abs(best[0]) - 1e-9):
                best = (d, t)
    return best
