# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Label editor canvas: multi-select, rulers, user guides, smart alignment guides, grid.
The label itself is drawn with the real renderer, so what you see is what prints."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..core.align import snap_1d
from ..core.model import Label
from ..core.render import render_label

MARGIN = 34
RULER = 18          # ruler band thickness (px)
HANDLE = 6
SNAP = 0.5          # grid snap (mm)
TOL_PX = 7          # smart-guide snap distance (screen pixels)

SMART = QColor(255, 61, 154)
USER = QColor(39, 196, 232)

_CURSORS = [Qt.SizeFDiagCursor, Qt.SizeVerCursor, Qt.SizeBDiagCursor, Qt.SizeHorCursor,
            Qt.SizeFDiagCursor, Qt.SizeVerCursor, Qt.SizeBDiagCursor, Qt.SizeHorCursor]


class Canvas(QWidget):
    selectionChanged = Signal(int)      # primary selected element index (-1 = none)
    liveChanged = Signal()              # while dragging
    committed = Signal()                # an edit finished (undo checkpoint)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.label = Label()
        self.variables: dict | None = None
        self.scale = 8.0                # screen pixels per mm
        self.sel: list = []             # selected element indices
        self.selected = -1              # primary selection
        self.snap = True                # grid snapping (0.5 mm)
        self.smart = True               # smart guides / snapping to edges and centres
        self.show_grid = False
        self.bg = QColor("#08241c")
        self.edge = QColor(120, 120, 120)
        self.ink = QColor(200, 210, 205)
        self._img: QImage | None = None
        self._buf = None
        self._drag = None
        self._marquee: QRectF | None = None
        self._smart_lines: list = []    # [("v"|"h", mm)] drawn while dragging
        self._guide_out = False
        self._hover: QPointF | None = None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.refresh()

    # ----------------------------------------------------------- state
    def set_label(self, label: Label, keep_selection=False):
        self.label = label
        if not keep_selection or any(i >= len(label.elements) for i in self.sel):
            self.select(-1)
        self.refresh()

    def set_variables(self, variables):
        self.variables = variables
        self.refresh()

    def select(self, i: int):
        self.set_selection([i] if i >= 0 else [], i)

    def set_selection(self, idx: list, primary: int | None = None):
        idx = [i for i in dict.fromkeys(idx) if 0 <= i < len(self.label.elements)]
        prim = primary if primary in idx else (idx[-1] if idx else -1)
        changed = prim != self.selected or idx != self.sel
        self.sel, self.selected = idx, prim
        if changed:
            self.selectionChanged.emit(prim)
        self.update()

    def select_all(self):
        self.set_selection(list(range(len(self.label.elements))))

    def set_scale(self, s: float):
        self.scale = max(2.0, min(60.0, s))
        self._resize()
        self.update()

    def fit(self, avail_w: int, avail_h: int):
        s = min((avail_w - 2 * MARGIN) / self.label.width, (avail_h - 2 * MARGIN) / self.label.height)
        self.set_scale(max(2.0, min(s, 30.0)))

    def refresh(self):
        img = render_label(self.label, variables=self.variables)
        self._buf = img.tobytes()                                        # keep alive for QImage
        self._img = QImage(self._buf, img.width, img.height, img.width, QImage.Format_Grayscale8)
        self._resize()
        self.update()

    def _resize(self):
        self.setMinimumSize(int(self.label.width * self.scale) + 2 * MARGIN,
                            int(self.label.height * self.scale) + 2 * MARGIN)

    def set_theme(self, bg: QColor, edge: QColor, ink: QColor | None = None):
        self.bg, self.edge = bg, edge
        if ink is not None:
            self.ink = ink
        self.update()

    # ----------------------------------------------------------- geometry helpers
    def _origin(self) -> tuple:
        """Top-left of the label on screen: centred when the widget is larger than the label."""
        ox = max(MARGIN, (self.width() - self.label.width * self.scale) / 2)
        oy = max(MARGIN, (self.height() - self.label.height * self.scale) / 2)
        return ox, oy

    def _to_mm(self, p: QPointF) -> tuple:
        ox, oy = self._origin()
        return (p.x() - ox) / self.scale, (p.y() - oy) / self.scale

    def _rect(self, el) -> QRectF:
        ox, oy = self._origin()
        return QRectF(ox + el.x * self.scale, oy + el.y * self.scale, el.w * self.scale, el.h * self.scale)

    def _label_rect(self) -> QRectF:
        ox, oy = self._origin()
        return QRectF(ox, oy, self.label.width * self.scale, self.label.height * self.scale)

    def _handles(self, r: QRectF) -> list:
        cx, cy = r.center().x(), r.center().y()
        pts = [(r.left(), r.top()), (cx, r.top()), (r.right(), r.top()), (r.right(), cy),
               (r.right(), r.bottom()), (cx, r.bottom()), (r.left(), r.bottom()), (r.left(), cy)]
        return [QRectF(x - HANDLE, y - HANDLE, 2 * HANDLE, 2 * HANDLE) for x, y in pts]

    def _handle_at(self, pos) -> int:
        if len(self.sel) == 1 and 0 <= self.selected < len(self.label.elements):
            for i, h in enumerate(self._handles(self._rect(self.label.elements[self.selected]))):
                if h.contains(pos):
                    return i
        return -1

    def _hit(self, pos) -> int:
        for i in range(len(self.label.elements) - 1, -1, -1):
            if self._rect(self.label.elements[i]).adjusted(-4, -4, 4, 4).contains(pos):
                return i
        return -1

    def _guide_at(self, pos) -> int:
        """Index of the user guide under the cursor (inside the label span or on the ruler)."""
        ox, oy = self._origin()
        lr = self._label_rect()
        for i, g in enumerate(self.label.guides):
            if g["o"] == "v":
                x = ox + g["p"] * self.scale
                if abs(pos.x() - x) <= 4 and lr.top() - RULER - 6 <= pos.y() <= lr.bottom() + 6:
                    return i
            else:
                y = oy + g["p"] * self.scale
                if abs(pos.y() - y) <= 4 and lr.left() - RULER - 6 <= pos.x() <= lr.right() + 6:
                    return i
        return -1

    def _ruler_zone(self, pos) -> str | None:
        """'h' when over the top ruler (drag out a horizontal guide), 'v' for the left ruler."""
        lr = self._label_rect()
        if lr.left() - 2 <= pos.x() <= lr.right() + 2 and lr.top() - RULER - 2 <= pos.y() < lr.top() - 2:
            return "h"
        if lr.top() - 2 <= pos.y() <= lr.bottom() + 2 and lr.left() - RULER - 2 <= pos.x() < lr.left() - 2:
            return "v"
        return None

    def _snap(self, v: float) -> float:
        return round(v / SNAP) * SNAP if self.snap else round(v, 2)

    def _targets(self, exclude: set) -> tuple:
        """x and y positions (mm) that dragged edges/centres snap to: label edges+centre, other elements, guides."""
        W, H = self.label.width, self.label.height
        xs, ys = [0.0, W / 2, W], [0.0, H / 2, H]
        for i, e in enumerate(self.label.elements):
            if i in exclude:
                continue
            xs += [e.x, e.x + e.w / 2, e.x + e.w]
            ys += [e.y, e.y + e.h / 2, e.y + e.h]
        for g in self.label.guides:
            (xs if g["o"] == "v" else ys).append(g["p"])
        return xs, ys

    # ----------------------------------------------------------- painting
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.fillRect(self.rect(), self.bg)
        lr = self._label_rect()
        ox, oy = lr.left(), lr.top()
        p.fillRect(lr.translated(3, 3), QColor(0, 0, 0, 50))
        p.fillRect(lr, Qt.white)
        if self._img:
            p.drawImage(lr, self._img)

        if self.show_grid:
            step = 1.0 if self.scale >= 12 else 2.0 if self.scale >= 6 else 5.0
            p.setPen(QPen(QColor(0, 120, 215, 55), 1))
            x = 0.0
            while x <= self.label.width + 1e-6:
                p.drawLine(QPointF(ox + x * self.scale, oy), QPointF(ox + x * self.scale, lr.bottom()))
                x += step
            y = 0.0
            while y <= self.label.height + 1e-6:
                p.drawLine(QPointF(ox, oy + y * self.scale), QPointF(lr.right(), oy + y * self.scale))
                y += step

        p.setPen(QPen(self.edge, 1))
        p.setBrush(Qt.NoBrush)
        p.drawRect(lr)
        self._paint_rulers(p, lr)

        # user guides
        p.setPen(QPen(USER, 1))
        for g in self.label.guides:
            if g["o"] == "v":
                x = ox + g["p"] * self.scale
                p.drawLine(QPointF(x, lr.top() - RULER), QPointF(x, lr.bottom() + 10))
            else:
                y = oy + g["p"] * self.scale
                p.drawLine(QPointF(lr.left() - RULER, y), QPointF(lr.right() + 10, y))

        # selection
        for i in self.sel:
            r = self._rect(self.label.elements[i])
            p.setPen(QPen(QColor(0, 120, 215), 1.5, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(r)
        if len(self.sel) == 1:
            r = self._rect(self.label.elements[self.selected])
            p.setPen(QPen(QColor(0, 120, 215), 1))
            p.setBrush(Qt.white)
            for h in self._handles(r):
                p.drawRect(h)

        # smart guides while dragging
        p.setPen(QPen(SMART, 1))
        for o, mm in self._smart_lines:
            if o == "v":
                x = ox + mm * self.scale
                p.drawLine(QPointF(x, lr.top() - 8), QPointF(x, lr.bottom() + 8))
            else:
                y = oy + mm * self.scale
                p.drawLine(QPointF(lr.left() - 8, y), QPointF(lr.right() + 8, y))

        if self._marquee is not None:
            p.setPen(QPen(QColor(0, 120, 215), 1, Qt.DashLine))
            p.setBrush(QColor(0, 120, 215, 30))
            p.drawRect(self._marquee)

    def _paint_rulers(self, p: QPainter, lr: QRectF):
        p.save()
        f = QFont(self.font())
        f.setPixelSize(9)
        p.setFont(f)
        step = 1 if self.scale >= 6 else 5
        label_every = 5 if self.scale >= 12 else 10
        tick_col = QColor(self.ink)
        tick_col.setAlpha(150)
        p.setPen(QPen(tick_col, 1))
        W, H = self.label.width, self.label.height
        mm = 0
        while mm <= W + 1e-6:
            x = lr.left() + mm * self.scale
            ln = 9 if mm % 10 == 0 else 6 if mm % 5 == 0 else 3
            p.drawLine(QPointF(x, lr.top() - 3), QPointF(x, lr.top() - 3 - ln))
            if mm % label_every == 0:
                p.drawText(QPointF(x + 2, lr.top() - 13), str(mm))
            mm += step
        mm = 0
        while mm <= H + 1e-6:
            y = lr.top() + mm * self.scale
            ln = 9 if mm % 10 == 0 else 6 if mm % 5 == 0 else 3
            p.drawLine(QPointF(lr.left() - 3, y), QPointF(lr.left() - 3 - ln, y))
            if mm % label_every == 0 and mm > 0:
                p.save()
                p.translate(lr.left() - 13, y - 2)
                p.rotate(-90)
                p.drawText(QPointF(0, 0), str(mm))
                p.restore()
            mm += step
        if self._hover is not None:                       # cursor markers on the rulers
            p.setPen(QPen(SMART, 1))
            hx, hy = self._hover.x(), self._hover.y()
            if lr.left() <= hx <= lr.right():
                p.drawLine(QPointF(hx, lr.top() - RULER), QPointF(hx, lr.top() - 3))
            if lr.top() <= hy <= lr.bottom():
                p.drawLine(QPointF(lr.left() - RULER, hy), QPointF(lr.left() - 3, hy))
        p.restore()

    # ----------------------------------------------------------- mouse
    def mousePressEvent(self, e):
        self.setFocus()
        pos = e.position()
        if e.button() != Qt.LeftButton:
            return
        zone = self._ruler_zone(pos)
        if zone:                                           # drag a new guide out of a ruler
            self.label.guides.append({"o": "h" if zone == "h" else "v", "p": 0.0})
            self._drag = ("guide", len(self.label.guides) - 1)
            self._move_guide(pos)
            return
        gi = self._guide_at(pos)
        if gi >= 0:
            self._drag = ("guide", gi)
            return
        h = self._handle_at(pos)
        if h >= 0:
            el = self.label.elements[self.selected]
            self._drag = ("resize", h, (el.x, el.y, el.w, el.h), self._to_mm(pos))
            return
        i = self._hit(pos)
        if i >= 0:
            if e.modifiers() & (Qt.ShiftModifier | Qt.ControlModifier):
                self.set_selection([k for k in self.sel if k != i] if i in self.sel else self.sel + [i], i)
                if i not in self.sel:
                    return
            elif i not in self.sel:
                self.select(i)
            else:
                self.selected = i
                self.selectionChanged.emit(i)
            orig = {k: (self.label.elements[k].x, self.label.elements[k].y,
                        self.label.elements[k].w, self.label.elements[k].h) for k in self.sel}
            self._drag = ("move", orig, self._to_mm(pos))
        else:
            if not e.modifiers() & Qt.ShiftModifier:
                self.select(-1)
            self._drag = ("marquee", pos, bool(e.modifiers() & Qt.ShiftModifier), list(self.sel))

    def _move_guide(self, pos):
        kind, gi = self._drag[0], self._drag[1]
        g = self.label.guides[gi]
        mx, my = self._to_mm(pos)
        g["p"] = round((mx if g["o"] == "v" else my) * 2) / 2 if self.snap else round(mx if g["o"] == "v" else my, 2)
        lr = self._label_rect()
        self._guide_out = (not lr.left() - 4 <= pos.x() <= lr.right() + 4) if g["o"] == "v" else \
                          (not lr.top() - 4 <= pos.y() <= lr.bottom() + 4)
        self.update()
        self.liveChanged.emit()

    def mouseMoveEvent(self, e):
        pos = e.position()
        self._hover = pos
        if not self._drag:
            h = self._handle_at(pos)
            if h >= 0:
                cur = QCursor(_CURSORS[h])
            elif self._ruler_zone(pos) == "h" or (self._guide_at(pos) >= 0 and
                                                  self.label.guides[self._guide_at(pos)]["o"] == "h"):
                cur = QCursor(Qt.SplitVCursor)
            elif self._ruler_zone(pos) == "v" or self._guide_at(pos) >= 0:
                cur = QCursor(Qt.SplitHCursor)
            else:
                cur = QCursor(Qt.SizeAllCursor if self._hit(pos) >= 0 else Qt.ArrowCursor)
            self.setCursor(cur)
            self.update()
            return
        kind = self._drag[0]
        alt = bool(e.modifiers() & Qt.AltModifier)
        smart = self.smart and not alt
        tol = TOL_PX / self.scale
        self._smart_lines = []
        if kind == "guide":
            self._move_guide(pos)
        elif kind == "move":
            orig, (sx, sy) = self._drag[1], self._drag[2]
            mx, my = self._to_mm(pos)
            dx, dy = mx - sx, my - sy
            bx0 = min(o[0] for o in orig.values()); by0 = min(o[1] for o in orig.values())
            bx1 = max(o[0] + o[2] for o in orig.values()); by1 = max(o[1] + o[3] for o in orig.values())
            xs, ys = self._targets(set(orig))
            sxr = snap_1d([bx0 + dx, (bx0 + bx1) / 2 + dx, bx1 + dx], xs, tol) if smart else None
            syr = snap_1d([by0 + dy, (by0 + by1) / 2 + dy, by1 + dy], ys, tol) if smart else None
            if sxr:
                dx += sxr[0]; self._smart_lines.append(("v", sxr[1]))
            else:
                dx = self._snap(bx0 + dx) - bx0
            if syr:
                dy += syr[0]; self._smart_lines.append(("h", syr[1]))
            else:
                dy = self._snap(by0 + dy) - by0
            for k, o in orig.items():
                el = self.label.elements[k]
                el.x, el.y = round(o[0] + dx, 3), round(o[1] + dy, 3)
            self.refresh()
            self.liveChanged.emit()
        elif kind == "resize":
            handle, (x, y, w, hgt), (sx, sy) = self._drag[1], self._drag[2], self._drag[3]
            mx, my = self._to_mm(pos)
            dx, dy = mx - sx, my - sy
            xs, ys = self._targets({self.selected})

            def edge(v, targets):
                r = snap_1d([v], targets, tol) if smart else None
                return (r[1], r) if r else (self._snap(v), None)
            x0, y0, x1, y1 = x, y, x + w, y + hgt
            if handle in (0, 6, 7):
                x0, r = edge(x + dx, xs)
                if r: self._smart_lines.append(("v", r[1]))
            if handle in (2, 3, 4):
                x1, r = edge(x + w + dx, xs)
                if r: self._smart_lines.append(("v", r[1]))
            if handle in (0, 1, 2):
                y0, r = edge(y + dy, ys)
                if r: self._smart_lines.append(("h", r[1]))
            if handle in (4, 5, 6):
                y1, r = edge(y + hgt + dy, ys)
                if r: self._smart_lines.append(("h", r[1]))
            if x1 - x0 < 0.5:
                x0, x1 = (x1 - 0.5, x1) if handle in (0, 6, 7) else (x0, x0 + 0.5)
            if y1 - y0 < 0.3:
                y0, y1 = (y1 - 0.3, y1) if handle in (0, 1, 2) else (y0, y0 + 0.3)
            el = self.label.elements[self.selected]
            el.x, el.y, el.w, el.h = round(x0, 3), round(y0, 3), round(x1 - x0, 3), round(y1 - y0, 3)
            self.refresh()
            self.liveChanged.emit()
        elif kind == "marquee":
            a = self._drag[1]
            self._marquee = QRectF(a, pos).normalized()
            self.update()

    def mouseReleaseEvent(self, e):
        d, self._drag = self._drag, None
        self._smart_lines = []
        if not d:
            return
        if d[0] == "guide":
            if self._guide_out:                            # dropped back onto the ruler / outside: delete
                del self.label.guides[d[1]]
            self.update()
        elif d[0] == "marquee":
            if self._marquee is not None:
                hit = [i for i, el in enumerate(self.label.elements) if self._marquee.intersects(self._rect(el))]
                base = d[3] if d[2] else []
                self.set_selection(base + hit)
            self._marquee = None
            self.update()
            return
        else:
            self.update()
        self.committed.emit()

    def clear_guides(self):
        if self.label.guides:
            self.label.guides.clear()
            self.update()
            self.committed.emit()

    def leaveEvent(self, e):
        self._hover = None
        self.update()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_A and e.modifiers() & Qt.ControlModifier:
            self.select_all()
            return
        if e.key() == Qt.Key_Escape:
            self.select(-1)
            return
        if self.sel:
            step = 2.0 if e.modifiers() & Qt.ShiftModifier else SNAP
            d = {Qt.Key_Left: (-step, 0), Qt.Key_Right: (step, 0), Qt.Key_Up: (0, -step), Qt.Key_Down: (0, step)}
            if e.key() in d:
                for i in self.sel:
                    el = self.label.elements[i]
                    el.x = round(el.x + d[e.key()][0], 3)
                    el.y = round(el.y + d[e.key()][1], 3)
                self.refresh()
                self.liveChanged.emit()
                self.committed.emit()
                return
        super().keyPressEvent(e)

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            self.set_scale(self.scale * (1.15 if e.angleDelta().y() > 0 else 1 / 1.15))
            e.accept()
        else:
            e.ignore()
