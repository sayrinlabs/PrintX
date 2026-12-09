# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Print dialog and batch-data dialog."""
from __future__ import annotations

import csv

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QPushButton, QRadioButton, QSlider, QSpinBox, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget, QHeaderView)

from ..core.model import Label
from ..core.render import find_variables
from ..drivers.base import PrintOptions
from ..i18n import _


def pil_to_pixmap(img, max_w=420) -> QPixmap:
    img = img.convert("L")
    buf = img.tobytes()
    q = QImage(buf, img.width, img.height, img.width, QImage.Format_Grayscale8).copy()
    pm = QPixmap.fromImage(q)
    return pm.scaledToWidth(max_w, Qt.SmoothTransformation) if pm.width() > max_w else pm


class PrintDialog(QDialog):
    """Collects print options. scopes: list of (key, text) shown as radio buttons."""

    def __init__(self, parent, printer_text: str, preview_img, scopes: list, density=3, flip=False, warning=""):
        super().__init__(parent)
        self.setWindowTitle(_("Print"))
        v = QVBoxLayout(self)
        pr = QLabel(f"<b>{printer_text}</b>")
        pr.setTextFormat(Qt.RichText)
        v.addWidget(pr)
        if warning:
            w = QLabel(warning)
            w.setWordWrap(True)
            w.setStyleSheet("color: #b36b00")
            v.addWidget(w)
        pv = QLabel()
        pv.setAlignment(Qt.AlignCenter)
        pv.setStyleSheet("background: white; border: 1px solid #aaa; padding: 6px")
        pv.setPixmap(pil_to_pixmap(preview_img))
        v.addWidget(pv)
        f = QFormLayout()
        self.copies = QSpinBox(); self.copies.setRange(1, 100); self.copies.setValue(1)
        self.density = QSlider(Qt.Horizontal); self.density.setRange(1, 5); self.density.setValue(density)
        self.density.setTickPosition(QSlider.TicksBelow)
        self.flip = QCheckBox(_("Rotate 180°")); self.flip.setChecked(flip)
        f.addRow(_("Copies"), self.copies)
        f.addRow(_("Darkness"), self.density)
        f.addRow(self.flip)
        v.addLayout(f)
        self.radios = []
        if len(scopes) > 1:
            v.addWidget(QLabel(_("What to print")))
        for i, (key, text) in enumerate(scopes):
            r = QRadioButton(text)
            r.setProperty("key", key)
            r.setChecked(i == 0)
            self.radios.append(r)
            if len(scopes) > 1:
                v.addWidget(r)
        bb = QDialogButtonBox(QDialogButtonBox.Cancel)
        ok = bb.addButton(_("Print"), QDialogButtonBox.AcceptRole)
        ok.setDefault(True)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def options(self) -> PrintOptions:
        return PrintOptions(density=self.density.value(), copies=self.copies.value(), flip=self.flip.isChecked())

    def scope(self) -> str:
        for r in self.radios:
            if r.isChecked():
                return r.property("key")
        return "current"


class DataPanel(QWidget):
    """Editable table of batch rows. Columns are the {{variables}} used in the label."""
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.vars: list = []
        self._loading = False
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.msg = QLabel(_("No variables yet") + "\n" + _("Use {{name}} in texts to insert data from a table."))
        self.msg.setAlignment(Qt.AlignCenter)
        self.msg.setStyleSheet("color: gray")
        self.table = QTableWidget(0, 0)
        self.table.itemChanged.connect(lambda _i: None if self._loading else self.changed.emit())
        self.bar = QWidget()
        row = QHBoxLayout(self.bar)
        row.setContentsMargins(0, 0, 0, 0)
        for text, fn in ((_("Add row"), lambda: self._add({}, True)), (_("Remove row"), self._remove),
                         (_("Import CSV…"), self._import)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        self.v.addWidget(self.msg)
        self.v.addWidget(self.table, 1)
        self.v.addWidget(self.bar)

    def load(self, label: Label):
        self._loading = True
        self.vars = find_variables(label)
        for r in label.rows:                                   # keep columns of already stored data
            for k in r:
                if k not in self.vars:
                    self.vars.append(k)
        self.table.clear()
        self.table.setRowCount(0)
        self.table.setColumnCount(len(self.vars))
        self.table.setHorizontalHeaderLabels(self.vars)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for r in label.rows:
            self._add(r)
        has = bool(self.vars)
        self.msg.setVisible(not has)
        self.table.setVisible(has)
        self.bar.setVisible(has)
        self._loading = False

    def _add(self, row: dict, notify=False):
        was, self._loading = self._loading, True
        n = self.table.rowCount()
        self.table.insertRow(n)
        for c, name in enumerate(self.vars):
            self.table.setItem(n, c, QTableWidgetItem(str(row.get(name, ""))))
        self._loading = was
        if notify:
            self.changed.emit()

    def _remove(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True) or \
               ([self.table.rowCount() - 1] if self.table.rowCount() else [])
        for r in rows:
            self.table.removeRow(r)
        self.changed.emit()

    def _import(self):
        path, _f = QFileDialog.getOpenFileName(self, _("Import CSV…"), "", "CSV (*.csv *.txt)")
        if not path:
            return
        with open(path, newline="", encoding="utf-8-sig") as fh:
            sample = fh.read(4096)
            fh.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
            except csv.Error:
                dialect = csv.excel
            for rec in csv.DictReader(fh, dialect=dialect):
                self._add({(k or "").strip(): (v or "") for k, v in rec.items()})
        self.changed.emit()

    def rows(self) -> list:
        out = []
        for r in range(self.table.rowCount()):
            row = {name: (self.table.item(r, c).text() if self.table.item(r, c) else "")
                   for c, name in enumerate(self.vars)}
            if any(row.values()):
                out.append(row)
        return out


class DataDialog(QDialog):
    def __init__(self, parent, label: Label):
        super().__init__(parent)
        self.setWindowTitle(_("Data for batch printing"))
        self.resize(560, 380)
        v = QVBoxLayout(self)
        self.panel = DataPanel()
        self.panel.load(label)
        self.table = self.panel.table if self.panel.vars else None
        v.addWidget(self.panel)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def rows(self) -> list:
        return self.panel.rows()
