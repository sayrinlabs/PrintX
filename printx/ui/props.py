# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Right-hand panels: label settings and element properties."""
from __future__ import annotations

import base64

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox,
                               QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QToolButton,
                               QVBoxLayout, QWidget)

from ..core import fonts
from ..core.model import BARCODE_TYPES, PRESETS, Element, Label
from ..i18n import _


def _spin(lo, hi, step=0.5, dec=1):
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setSingleStep(step)
    s.setDecimals(dec)
    s.setKeyboardTracking(False)
    return s


class LabelPanel(QGroupBox):
    changed = Signal()

    def __init__(self):
        super().__init__(_("Label"))
        self.label: Label | None = None
        self._loading = False
        f = QFormLayout(self)
        self.name = QLineEdit()
        self.preset = QComboBox()
        self.preset.addItem(_("Custom"), None)
        for w, h in PRESETS:
            self.preset.addItem(f"{w} × {h} mm", (w, h))
        self.w, self.h = _spin(5, 400), _spin(5, 400)
        f.addRow(_("Name"), self.name)
        f.addRow(_("Size preset"), self.preset)
        f.addRow(_("Width (mm)"), self.w)
        f.addRow(_("Height (mm)"), self.h)
        self.name.editingFinished.connect(self._name)
        self.preset.activated.connect(self._preset)
        self.w.valueChanged.connect(self._size)
        self.h.valueChanged.connect(self._size)

    def set_label(self, label: Label):
        self.label = label
        self._loading = True
        self.name.setText(label.name)
        self.w.setValue(label.width)
        self.h.setValue(label.height)
        self._sync_preset()
        self._loading = False

    def _sync_preset(self):
        i = 0
        for k in range(1, self.preset.count()):
            if self.preset.itemData(k) == (self.label.width, self.label.height):
                i = k
        self.preset.setCurrentIndex(i)

    def _name(self):
        if self.label and not self._loading:
            self.label.name = self.name.text()

    def _preset(self, i):
        d = self.preset.itemData(i)
        if d and self.label:
            self.w.setValue(d[0])
            self.h.setValue(d[1])

    def _size(self):
        if self._loading or not self.label:
            return
        self.label.width, self.label.height = self.w.value(), self.h.value()
        self._sync_preset()
        self.changed.emit()


class PropsPanel(QWidget):
    """Edits the selected element. Emits `edited` after each change."""
    edited = Signal()

    def __init__(self):
        super().__init__()
        self.el: Element | None = None
        self._loading = False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.empty = QLabel(_("Select an element to edit it."))
        self.empty.setWordWrap(True)
        self.empty.setStyleSheet("color: gray; padding: 8px")
        root.addWidget(self.empty)

        # geometry
        self.geo = QGroupBox(_("Position and size (mm)"))
        g = QFormLayout(self.geo)
        self.x, self.y = _spin(-400, 400), _spin(-400, 400)
        self.w, self.h = _spin(0.2, 400), _spin(0.2, 400)
        self.rot = QComboBox()
        for r in (0, 90, 180, 270):
            self.rot.addItem(f"{r}°", r)
        row = QHBoxLayout(); row.addWidget(self.x); row.addWidget(self.y)
        g.addRow("X / Y", row)
        row = QHBoxLayout(); row.addWidget(self.w); row.addWidget(self.h)
        g.addRow("W / H", row)
        g.addRow(_("Rotation"), self.rot)
        root.addWidget(self.geo)

        # text
        self.g_text = QGroupBox(_("Text"))
        t = QFormLayout(self.g_text)
        self.text = QPlainTextEdit()
        self.text.setFixedHeight(70)
        self.font = QComboBox()
        self.font.setEditable(False)
        self.size = _spin(1, 400, 0.5)
        self.bold, self.italic = QToolButton(), QToolButton()
        for b, s in ((self.bold, "B"), (self.italic, "I")):
            b.setText(s)
            b.setCheckable(True)
        self.bold.setStyleSheet("font-weight: bold"); self.italic.setStyleSheet("font-style: italic")
        self.align = QComboBox()
        for a, n in (("left", _("Left")), ("center", _("Center")), ("right", _("Right"))):
            self.align.addItem(n, a)
        self.valign = QComboBox()
        for a, n in (("top", _("Top")), ("middle", _("Middle")), ("bottom", _("Bottom"))):
            self.valign.addItem(n, a)
        self.fit, self.invert = QCheckBox(_("Shrink to fit")), QCheckBox(_("White on black"))
        t.addRow(self.text)
        t.addRow(_("Font"), self.font)
        row = QHBoxLayout(); row.addWidget(self.size); row.addWidget(self.bold); row.addWidget(self.italic)
        t.addRow(_("Size (pt)"), row)
        t.addRow(_("Align"), self.align)
        t.addRow(_("Vertical"), self.valign)
        t.addRow(self.fit)
        t.addRow(self.invert)
        hint = QLabel(_("Use {{name}} in texts to insert data from a table."))
        hint.setStyleSheet("color: gray; font-size: 11px")
        hint.setWordWrap(True)
        t.addRow(hint)
        root.addWidget(self.g_text)

        # qr / barcode
        self.g_code = QGroupBox(_("Content"))
        c = QFormLayout(self.g_code)
        self.data = QLineEdit()
        self.code = QComboBox()
        self.code.addItems(BARCODE_TYPES)
        self.show_text = QCheckBox(_("Show text"))
        self.ecc = QComboBox()
        self.ecc.addItems(["L", "M", "Q", "H"])
        c.addRow(self.data)
        self.row_code = (QLabel(_("Type")), self.code)
        c.addRow(*self.row_code)
        c.addRow(self.show_text)
        self.row_ecc = (QLabel(_("Error correction")), self.ecc)
        c.addRow(*self.row_ecc)
        root.addWidget(self.g_code)

        # image
        self.g_img = QGroupBox(_("Image"))
        i = QVBoxLayout(self.g_img)
        self.pick = QPushButton(_("Choose image…"))
        self.dither = QCheckBox(_("Dither"))
        i.addWidget(self.pick); i.addWidget(self.dither)
        root.addWidget(self.g_img)

        # shape
        self.g_shape = QGroupBox(_("Rectangle"))
        s = QFormLayout(self.g_shape)
        self.stroke = _spin(0.1, 10, 0.1, 2)
        self.fill = QCheckBox(_("Filled"))
        s.addRow(_("Line thickness (mm)"), self.stroke)
        s.addRow(self.fill)
        root.addWidget(self.g_shape)
        root.addStretch(1)

        self._wire()
        self.set_element(None)
        self._fonts_loaded = False

    def load_fonts(self):
        if self._fonts_loaded:
            return
        self._fonts_loaded = True
        self.font.addItem("(default)", "")
        for fam in fonts.families():
            self.font.addItem(fam, fam)
        if self.el:
            self._load()

    # ------------------------------------------------------------ binding
    def _wire(self):
        def num(attr, w):
            w.valueChanged.connect(lambda v: self._set(attr, float(v)))
        for attr, w in (("x", self.x), ("y", self.y), ("w", self.w), ("h", self.h), ("size", self.size),
                        ("stroke", self.stroke)):
            num(attr, w)
        self.rot.activated.connect(lambda i: self._set("rotation", self.rot.itemData(i)))
        self.text.textChanged.connect(lambda: self._set("text", self.text.toPlainText()))
        self.font.activated.connect(lambda i: self._set("font", self.font.itemData(i) or ""))
        self.bold.toggled.connect(lambda v: self._set("bold", v))
        self.italic.toggled.connect(lambda v: self._set("italic", v))
        self.align.activated.connect(lambda i: self._set("align", self.align.itemData(i)))
        self.valign.activated.connect(lambda i: self._set("valign", self.valign.itemData(i)))
        self.fit.toggled.connect(lambda v: self._set("fit", v))
        self.invert.toggled.connect(lambda v: self._set("invert", v))
        self.data.textChanged.connect(lambda v: self._set("data", v))
        self.code.activated.connect(lambda i: self._set("code", self.code.itemText(i)))
        self.show_text.toggled.connect(lambda v: self._set("show_text", v))
        self.ecc.activated.connect(lambda i: self._set("ecc", self.ecc.itemText(i)))
        self.dither.toggled.connect(lambda v: self._set("dither", v))
        self.fill.toggled.connect(lambda v: self._set("fill", v))
        self.pick.clicked.connect(self._pick_image)

    def _set(self, attr, value):
        if self._loading or self.el is None:
            return
        setattr(self.el, attr, value)
        self.edited.emit()

    def _pick_image(self):
        path, _f = QFileDialog.getOpenFileName(self, _("Choose image…"), "", _("Images (*.png *.jpg *.jpeg *.bmp)"))
        if path and self.el is not None:
            with open(path, "rb") as fh:
                self.el.image_b64 = base64.b64encode(fh.read()).decode()
            self.edited.emit()

    # ------------------------------------------------------------ show element
    def set_element(self, el: Element | None):
        self.el = el
        self._load()

    def _load(self):
        el = self.el
        self._loading = True
        vis = el is not None
        self.empty.setVisible(not vis)
        self.geo.setVisible(vis)
        t = el.type if el else ""
        self.g_text.setVisible(t == "text")
        self.g_code.setVisible(t in ("qr", "barcode"))
        self.g_img.setVisible(t == "image")
        self.g_shape.setVisible(t in ("rect", "line"))
        self.g_shape.setTitle(_("Line") if t == "line" else _("Rectangle"))
        if el:
            for w, v in ((self.x, el.x), (self.y, el.y), (self.w, el.w), (self.h, el.h), (self.size, el.size),
                         (self.stroke, el.stroke)):
                w.setValue(v)
            self.rot.setCurrentIndex(max(0, self.rot.findData(el.rotation)))
            if self.text.toPlainText() != el.text:
                self.text.setPlainText(el.text)
            self.font.setCurrentIndex(max(0, self.font.findData(el.font)))
            self.bold.setChecked(el.bold); self.italic.setChecked(el.italic)
            self.align.setCurrentIndex(self.align.findData(el.align))
            self.valign.setCurrentIndex(self.valign.findData(el.valign))
            self.fit.setChecked(el.fit); self.invert.setChecked(el.invert)
            self.data.setText(el.data)
            self.code.setCurrentText(el.code)
            self.show_text.setChecked(el.show_text)
            self.ecc.setCurrentText(el.ecc)
            for w in self.row_code + (self.show_text,):
                w.setVisible(t == "barcode")
            for w in self.row_ecc:
                w.setVisible(t == "qr")
            self.dither.setChecked(el.dither)
            self.fill.setChecked(el.fill)
            self.fill.setVisible(t == "rect")
        self._loading = False

    def refresh_geometry(self):
        """Called while dragging on the canvas."""
        if self.el:
            self._loading = True
            for w, v in ((self.x, self.el.x), (self.y, self.el.y), (self.w, self.el.w), (self.h, self.el.h)):
                w.setValue(v)
            self._loading = False
