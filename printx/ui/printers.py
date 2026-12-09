# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Printers panel: scan, connect, live battery."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QProgressBar,
                               QPushButton, QVBoxLayout, QWidget)

from ..drivers.base import PrinterInfo, PrinterStatus
from ..i18n import _


def battery_color(pct: int) -> str:
    return "#2e9e4f" if pct > 50 else "#e0a100" if pct > 25 else "#d13438"


class PrintersPanel(QWidget):
    scanRequested = Signal()
    connectRequested = Signal(object)
    disconnectRequested = Signal()
    refreshRequested = Signal()

    def __init__(self):
        super().__init__()
        self.infos: list = []
        self.connected_key: str | None = None
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 6, 6, 6)
        top = QHBoxLayout()
        self.scan_btn = QPushButton(_("Scan"))
        self.scan_btn.clicked.connect(self.scanRequested)
        top.addWidget(self.scan_btn)
        top.addStretch(1)
        v.addLayout(top)
        self.list = QListWidget()
        self.list.setSpacing(2)
        self.list.currentRowChanged.connect(self._update_buttons)
        self.list.itemDoubleClicked.connect(lambda _i: self._connect())
        v.addWidget(self.list, 1)
        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("color: gray")
        v.addWidget(self.hint)

        box = QFrame()
        box.setFrameShape(QFrame.StyledPanel)
        b = QVBoxLayout(box)
        self.title = QLabel(_("Not connected"))
        self.title.setStyleSheet("font-weight: bold")
        self.title.setWordWrap(True)
        self.sub = QLabel("")
        self.sub.setWordWrap(True)
        self.sub.setStyleSheet("color: gray")
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(True)
        self.bar.setFormat(_("Battery") + " %p%")
        self.bar.hide()
        row = QHBoxLayout()
        self.btn = QPushButton(_("Connect"))
        self.btn.clicked.connect(self._connect)
        self.refresh_btn = QPushButton(_("Refresh"))
        self.refresh_btn.clicked.connect(self.refreshRequested)
        row.addWidget(self.btn)
        row.addWidget(self.refresh_btn)
        b.addWidget(self.title)
        b.addWidget(self.sub)
        b.addWidget(self.bar)
        b.addLayout(row)
        v.addWidget(box)
        self._update_buttons()

    # ------------------------------------------------------------ list
    def set_scanning(self, on: bool):
        self.scan_btn.setEnabled(not on)
        self.scan_btn.setText(_("Scanning…") if on else _("Scan"))
        if on:
            self.hint.setText("")

    def set_printers(self, infos: list):
        sel = self.selected_info()
        self.infos = list(infos)
        self.list.clear()
        for info in self.infos:
            it = QListWidgetItem(self._label(info))
            it.setData(Qt.UserRole, info.key)
            self.list.addItem(it)
        if not self.infos:
            self.hint.setText(_("No printers found. Switch the printer on, close other apps that use it, "
                                "and scan again."))
        else:
            self.hint.setText("")
            keys = [i.key for i in self.infos]
            self.list.setCurrentRow(keys.index(sel.key) if sel and sel.key in keys else 0)
        self._update_buttons()

    def _label(self, info: PrinterInfo) -> str:
        dot = "● " if info.key == self.connected_key else "○ "
        sig = f"   {info.rssi} dBm" if info.rssi is not None else ""
        return f"{dot}{info.name}{sig}"

    def selected_info(self) -> PrinterInfo | None:
        i = self.list.currentRow()
        return self.infos[i] if 0 <= i < len(self.infos) else None

    def _connect(self):
        if self.connected_key and self.selected_info() and self.selected_info().key == self.connected_key:
            self.disconnectRequested.emit()
        elif self.selected_info():
            self.connectRequested.emit(self.selected_info())

    def _update_buttons(self, *_a):
        info = self.selected_info()
        is_conn = bool(info and info.key == self.connected_key)
        self.btn.setEnabled(info is not None)
        self.btn.setText(_("Disconnect") if is_conn else _("Connect"))
        self.refresh_btn.setEnabled(self.connected_key is not None)

    # ------------------------------------------------------------ state
    def set_connecting(self, info: PrinterInfo):
        self.title.setText(info.name)
        self.sub.setText(_("Connecting…"))
        self.btn.setEnabled(False)

    def set_connected(self, info: PrinterInfo, status: PrinterStatus, experimental: bool = False):
        self.connected_key = info.key
        if info.key not in [i.key for i in self.infos]:
            self.infos.append(info)
            self.list.addItem(QListWidgetItem(""))
            self.list.setCurrentRow(len(self.infos) - 1)
        for n, i in enumerate(self.infos):
            self.list.item(n).setText(self._label(i))
        self.title.setText(info.name)
        txt = _("Connected")
        if experimental:
            txt += f" · {_('experimental')}"
        self.sub.setText(txt)
        self.set_status(status)
        self._update_buttons()

    def set_status(self, st: PrinterStatus):
        if st.battery is None:
            self.bar.hide()
            self.sub.setText(self.sub.text().split("\n")[0] + f"\n{_('Battery')}: {_('unknown')}")
            return
        self.bar.show()
        self.bar.setValue(st.battery)
        self.bar.setStyleSheet(f"QProgressBar::chunk {{ background: {battery_color(st.battery)}; }}"
                               "QProgressBar { text-align: center; }")
        if st.battery_steps:
            self.bar.setFormat(f"{_('Battery')} {st.battery_steps[0]}/{st.battery_steps[1]}  (~%p%)")
        else:
            self.bar.setFormat(_("Battery") + " %p%")
        self.sub.setText(self.sub.text().split("\n")[0])

    def set_disconnected(self, message: str = ""):
        self.connected_key = None
        self.title.setText(_("Not connected"))
        self.sub.setText(message)
        self.bar.hide()
        for n, i in enumerate(self.infos):
            self.list.item(n).setText(self._label(i))
        self._update_buttons()
