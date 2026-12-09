# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Main window of Sayrin PrintX."""
from __future__ import annotations

import copy
import json
import os
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame,
                               QHBoxLayout, QLabel, QMainWindow, QMessageBox, QProgressBar, QPushButton,
                               QScrollArea, QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from .. import APP_NAME, __version__, drivers, i18n
from ..core import fonts
from ..core.model import Element, Label
from ..core.render import find_variables, render_label
from ..drivers.base import PrintOptions
from ..i18n import _
from ..payload import Document, label_from_image, load_document
from .. import sysprinter
from ..sysprinter import page_looks_clipped
from ..service import PrinterService
from ..core import align as alignmod
from .canvas import Canvas
from .icons import make_icon
from .dialogs import DataDialog, DataPanel, PrintDialog
from .printers import PrintersPanel
from .props import LabelPanel, PropsPanel
from .theme import colors, qcolor, stylesheet

ASSETS = Path(__file__).resolve().parent.parent / "assets"

FILE_FILTER = "Label files (*.printx *.json)"


class Bridge(QObject):
    """Moves service events (loop thread) to the GUI thread."""
    event = Signal(str, object)


class History:
    def __init__(self, first: str):
        self.stack, self.i = [first], 0

    def push(self, snap: str) -> bool:
        if snap == self.stack[self.i]:
            return False
        del self.stack[self.i + 1:]
        self.stack.append(snap)
        self.stack = self.stack[-100:]
        self.i = len(self.stack) - 1
        return True

    def undo(self):
        if self.i > 0:
            self.i -= 1
            return self.stack[self.i]

    def redo(self):
        if self.i < len(self.stack) - 1:
            self.i += 1
            return self.stack[self.i]


class MainWindow(QMainWindow):
    def __init__(self, service: PrinterService | None = None, scan_on_start: bool = True,
                 system_printer: bool | None = None, system_printer_port: int | None = None):
        super().__init__()
        self.settings = QSettings("Sayrin", "PrintX")
        self.bridge = Bridge()
        self.bridge.event.connect(self._on_event)
        self.service = service or PrinterService()
        self.service.on_event = self.bridge.event.emit
        self.label = Label(name=_("Untitled"))
        self.path: Path | None = None
        self.extra_labels: list = []
        self.dirty = False
        self.history = History(self.label.dumps())
        self._commit_timer = QTimer(self, singleShot=True, interval=350)
        self._commit_timer.timeout.connect(self._commit)
        self._autoconnect = self.settings.value("last_printer", "", str)
        self._print_error_dialog = False
        self.theme = self.settings.value("theme", "dark", str)

        self.setWindowTitle(APP_NAME)
        if (ASSETS / "icon.png").exists():
            self.setWindowIcon(QIcon(str(ASSETS / "icon.png")))
        self.resize(1280, 760)
        self._build_ui()
        self._build_actions()
        self.set_theme(self.theme)
        self._load_label(self.label, first=True)
        threading.Thread(target=lambda: (fonts.index(), self.bridge.event.emit("fonts_ready", None)),
                         daemon=True).start()
        if scan_on_start:
            QTimer.singleShot(600, self.scan)
        self.sysprinter = None
        self._sys_port = sysprinter.DEFAULT_PORT if system_printer_port is None else system_printer_port
        if system_printer is None:
            system_printer = self.settings.value("sys_printer", "true") in (True, "true")
        if system_printer:
            self.sys_chk.setChecked(True)          # starts the printer via the toggled handler
        self._update_sys_ui()

    # ------------------------------------------------------------------ UI
    def _card(self) -> QFrame:
        f = QFrame()
        f.setObjectName("card")
        return f

    def _page(self, title: str, subtitle: str, widgets=()):
        """A page = header (title, subtitle, right-side widgets) + body layout."""
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(6, 4, 6, 0)
        v.setSpacing(12)
        head = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(0)
        t = QLabel(title); t.setObjectName("title")
        st = QLabel(subtitle); st.setObjectName("subtitle")
        col.addWidget(t); col.addWidget(st)
        head.addLayout(col)
        head.addStretch(1)
        for w in widgets:
            head.addWidget(w)
        v.addLayout(head)
        body = QHBoxLayout()
        body.setSpacing(12)
        v.addLayout(body, 1)
        return page, body

    def _build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(14, 14, 14, 14)
        h.setSpacing(14)

        # ---------------- sidebar
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(214)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(12, 14, 12, 12)
        sv.setSpacing(4)
        logo = QHBoxLayout()
        ic = QLabel()
        if (ASSETS / "icon.png").exists():
            ic.setPixmap(QPixmap(str(ASSETS / "icon.png")).scaled(38, 38, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        col = QVBoxLayout(); col.setSpacing(0)
        lt = QLabel("PRINTX"); lt.setObjectName("logo")
        ls = QLabel("Sayrin Labs · v" + __version__); ls.setObjectName("logoSub")
        col.addWidget(lt); col.addWidget(ls)
        logo.addWidget(ic); logo.addLayout(col); logo.addStretch(1)
        sv.addLayout(logo)
        sv.addSpacing(14)
        self.nav = QButtonGroup(self)
        self.nav.setExclusive(True)
        for i, text in enumerate(("✎  " + _("Editor"), "⎙  " + _("Printers"), "▦  " + _("Data"),
                                  "⚙  " + _("Settings"))):
            b = QPushButton(text)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _c=False, n=i: self.show_page(n))
            self.nav.addButton(b, i)
            sv.addWidget(b)
        sv.addStretch(1)
        self.status_printer = QLabel("")
        self.status_printer.setWordWrap(True)
        sv.addWidget(self.status_printer)
        self.theme_btn = QPushButton("")
        self.theme_btn.setObjectName("nav")
        self.theme_btn.setCursor(Qt.PointingHandCursor)
        self.theme_btn.clicked.connect(self.toggle_theme)
        sv.addWidget(self.theme_btn)
        h.addWidget(side)

        self.stack = QStackedWidget()
        h.addWidget(self.stack, 1)

        # ---------------- editor page
        self.progress = QProgressBar()
        self.progress.setFixedWidth(150)
        self.progress.hide()
        self.print_btn = QPushButton("⎙  " + _("Print…"))
        self.print_btn.setObjectName("primary")
        self.print_btn.clicked.connect(self.print_dialog)
        head_btns = []
        for text, fn in ((_("New"), self.new_label), (_("Open…"), self.open_dialog), (_("Save"), self.save),
                         ("PNG", self.export_png)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            head_btns.append(b)
        page, body = self._page(_("Label editor"), _("Drag, resize and print · single or batch"),
                                head_btns + [self.progress, self.print_btn])
        self.canvas = Canvas()
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.canvas)
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignCenter)
        left = self._card()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(10, 10, 10, 10)
        tb = QHBoxLayout()
        tb.setSpacing(6)
        tb.addWidget(QLabel(_("Add") + ":"))
        for t, key in ((_("Text"), "text"), (_("QR code"), "qr"), (_("Barcode"), "barcode"),
                       (_("Image"), "image"), (_("Rectangle"), "rect"), (_("Line"), "line")):
            b = QToolButton()
            b.setText(t)
            b.clicked.connect(lambda _c=False, k=key: self.add_element(k))
            tb.addWidget(b)
        tb.addStretch(1)
        self.undo_btn, self.redo_btn = QToolButton(), QToolButton()
        self.undo_btn.setText("↶"); self.undo_btn.setToolTip(_("Undo")); self.undo_btn.clicked.connect(self.undo)
        self.redo_btn.setText("↷"); self.redo_btn.setToolTip(_("Redo")); self.redo_btn.clicked.connect(self.redo)
        zo, zi, zf = QToolButton(), QToolButton(), QToolButton()
        zo.setText("−"); zi.setText("+"); zf.setText(_("Fit"))
        zo.setToolTip(_("Zoom out")); zi.setToolTip(_("Zoom in"))
        zo.clicked.connect(lambda: self.canvas.set_scale(self.canvas.scale / 1.25))
        zi.clicked.connect(lambda: self.canvas.set_scale(self.canvas.scale * 1.25))
        zf.clicked.connect(self.fit)
        for w in (self.undo_btn, self.redo_btn, zo, zi, zf):
            tb.addWidget(w)
        lv.addLayout(tb)

        tb2 = QHBoxLayout()
        tb2.setSpacing(4)
        tb2.addWidget(QLabel(_("Align") + ":"))
        self.align_btns = []
        tips = {"left": _("Align left"), "hcenter": _("Center horizontally"), "right": _("Align right"),
                "top": _("Align top"), "vmiddle": _("Center vertically"), "bottom": _("Align bottom"),
                "dist_h": _("Distribute horizontally"), "dist_v": _("Distribute vertically")}
        for kind in ("left", "hcenter", "right", "top", "vmiddle", "bottom", "dist_h", "dist_v"):
            b = QToolButton()
            b.setToolTip(tips[kind])
            b.setProperty("kind", kind)
            b.clicked.connect(lambda _c=False, k=kind: self.align(k))
            self.align_btns.append(b)
            tb2.addWidget(b)
            if kind in ("bottom",):
                tb2.addSpacing(8)
        tb2.addSpacing(14)
        self.smart_btn = QToolButton(); self.smart_btn.setText(_("Guides")); self.smart_btn.setCheckable(True)
        self.smart_btn.setChecked(True); self.smart_btn.setToolTip(_("Snap to edges, centres and guides (hold Alt to disable)"))
        self.smart_btn.toggled.connect(lambda v: setattr(self.canvas, "smart", v))
        self.grid_btn = QToolButton(); self.grid_btn.setText(_("Grid")); self.grid_btn.setCheckable(True)
        self.grid_btn.setToolTip(_("Show grid"))
        self.grid_btn.toggled.connect(self._toggle_grid)
        clr = QToolButton(); clr.setText(_("Clear guides"))
        clr.setToolTip(_("Drag from a ruler to add a guide; drag it back to remove it"))
        clr.clicked.connect(lambda: self.canvas.clear_guides())
        for w in (self.smart_btn, self.grid_btn, clr):
            tb2.addWidget(w)
        tb2.addStretch(1)
        self.sel_info = QLabel("")
        self.sel_info.setObjectName("subtitle")
        tb2.addWidget(self.sel_info)
        lv.addLayout(tb2)
        lv.addWidget(self.scroll, 1)
        self.status_size = QLabel("")
        self.status_size.setObjectName("subtitle")
        lv.addWidget(self.status_size)
        body.addWidget(left, 1)

        self.label_panel = LabelPanel()
        self.props = PropsPanel()
        holder = QWidget()
        pv = QVBoxLayout(holder)
        pv.setContentsMargins(4, 4, 4, 4)
        pv.addWidget(self.label_panel)
        pv.addWidget(self.props, 1)
        sc = QScrollArea()
        sc.setWidget(holder)
        sc.setWidgetResizable(True)
        right = self._card()
        right.setFixedWidth(340)
        rv = QVBoxLayout(right)
        rv.setContentsMargins(6, 6, 6, 6)
        rv.addWidget(sc)
        body.addWidget(right)
        self.stack.addWidget(page)

        # ---------------- printers page
        self.printers = PrintersPanel()
        page, body = self._page(_("Printers"), _("Bluetooth printers · live battery level"))
        card = self._card()
        card.setMaximumWidth(620)
        cv = QVBoxLayout(card)
        cv.addWidget(self.printers)
        body.addWidget(card)
        body.addStretch(1)
        self.stack.addWidget(page)

        # ---------------- data page
        self.data_panel = DataPanel()
        page, body = self._page(_("Data"), _("Data for batch printing"))
        card = self._card()
        dv = QVBoxLayout(card)
        dv.setContentsMargins(14, 14, 14, 14)
        dv.addWidget(self.data_panel)
        body.addWidget(card, 1)
        self.stack.addWidget(page)
        self.data_panel.changed.connect(self._on_data_edited)

        # ---------------- settings page
        page, body = self._page(_("Settings"), f"{APP_NAME} {__version__}  ·  © 2026 Sayrin Labs  ·  info@sayrin.com")
        card = self._card()
        card.setMaximumWidth(560)
        form = QFormLayout(card)
        form.setContentsMargins(20, 20, 20, 20)
        form.setVerticalSpacing(14)
        self.lang_box = QComboBox()
        for code, name in (("en", "English"), ("tr", "Türkçe")):
            self.lang_box.addItem(name, code)
        self.lang_box.setCurrentIndex(max(0, self.lang_box.findData(i18n._current)))
        self.lang_box.activated.connect(self._set_language)
        self.theme_box = QComboBox()
        self.theme_box.addItem(_("Dark"), "dark")
        self.theme_box.addItem(_("Light"), "light")
        self.theme_box.setCurrentIndex(self.theme_box.findData(self.theme))
        self.theme_box.activated.connect(lambda i: self.set_theme(self.theme_box.itemData(i)))
        self.auto_chk = QCheckBox(_("Connect to the last printer automatically"))
        self.auto_chk.setChecked(self.settings.value("autoconnect", "true") in (True, "true"))
        self.auto_chk.toggled.connect(lambda v: self.settings.setValue("autoconnect", v))
        drv_btn = QPushButton(_("Open driver folder"))
        drv_btn.clicked.connect(self._open_driver_folder)
        about = QPushButton(_("About"))
        about.clicked.connect(self.about)
        form.addRow(_("Language"), self.lang_box)
        form.addRow(_("Theme"), self.theme_box)
        form.addRow(self.auto_chk)
        self.user_drv_chk = QCheckBox(_("Load drivers from the drivers folder"))
        self.user_drv_chk.setToolTip(_("Driver files are Python code. Only enable this for drivers you trust."))
        self.user_drv_chk.setChecked(self.settings.value("user_drivers", "false") in (True, "true"))
        self.user_drv_chk.toggled.connect(self._set_user_drivers)
        warn = QLabel(_("Driver files are Python code. Only enable this for drivers you trust."))
        warn.setObjectName("subtitle")
        warn.setWordWrap(True)
        form.addRow(_("Drivers"), drv_btn)
        form.addRow(self.user_drv_chk)
        form.addRow(warn)
        form.addRow(about)
        body.addWidget(card)

        # ---- system printer card
        card2 = self._card()
        card2.setMaximumWidth(560)
        f2 = QFormLayout(card2)
        f2.setContentsMargins(20, 20, 20, 20)
        f2.setVerticalSpacing(12)
        title = QLabel(_("System printer"))
        title.setStyleSheet("font-size: 16px; font-weight: 700")
        f2.addRow(title)
        hint = QLabel(_("Lets every program on this computer (Word, PDF readers, Excel, browsers) print to "
                        "PrintX. PrintX must be running."))
        hint.setObjectName("subtitle")
        hint.setWordWrap(True)
        f2.addRow(hint)
        self.sys_chk = QCheckBox(_("Enable the system printer"))
        self.sys_chk.toggled.connect(self._toggle_sys_printer)
        f2.addRow(self.sys_chk)
        self.sys_mode = QComboBox()
        self.sys_mode.addItem(_("Open in the editor"), "editor")
        self.sys_mode.addItem(_("Print directly"), "print")
        self.sys_mode.setCurrentIndex(max(0, self.sys_mode.findData(self.settings.value("sys_mode", "editor", str))))
        self.sys_mode.activated.connect(lambda i: self.settings.setValue("sys_mode", self.sys_mode.itemData(i)))
        f2.addRow(_("Incoming pages"), self.sys_mode)
        self.sys_url = QLabel("")
        self.sys_url.setTextInteractionFlags(Qt.TextSelectableByMouse)
        f2.addRow(_("Address"), self.sys_url)
        self.sys_add = QPushButton(_("Add to this computer"))
        self.sys_add.clicked.connect(self._add_sys_printer)
        f2.addRow(self.sys_add)
        steps = QLabel(_("If adding fails, add it by hand: Settings > Printers & scanners > Add device > "
                         "Add manually > Select a shared printer by name > paste the address above."))
        steps.setObjectName("subtitle")
        steps.setWordWrap(True)
        f2.addRow(steps)
        col = QVBoxLayout()
        col.addWidget(card2)
        col.addStretch(1)
        body.addLayout(col)
        body.addStretch(1)
        self.stack.addWidget(page)

        # ---------------- toast
        self.toast_label = QLabel("", root)
        self.toast_label.setObjectName("toast")
        self.toast_label.hide()
        self._toast_timer = QTimer(self, singleShot=True)
        self._toast_timer.timeout.connect(self.toast_label.hide)

        self.canvas.selectionChanged.connect(self._on_selection)
        self.canvas.liveChanged.connect(self.props.refresh_geometry)
        self.canvas.committed.connect(self._schedule_commit)
        self.props.edited.connect(self._on_props_edited)
        self.label_panel.changed.connect(self._on_label_changed)
        self.printers.scanRequested.connect(self.scan)
        self.printers.connectRequested.connect(self.connect_printer)
        self.printers.disconnectRequested.connect(lambda: self.service.disconnect())
        self.printers.refreshRequested.connect(lambda: self.service.refresh_status())
        self.nav.button(0).setChecked(True)
        self._root = root

    def toast(self, text: str, ms: int = 4000):
        self.toast_label.setText(text)
        self.toast_label.adjustSize()
        r = self._root.rect()
        self.toast_label.move((r.width() - self.toast_label.width()) // 2, r.height() - 70)
        self.toast_label.show()
        self.toast_label.raise_()
        self._toast_timer.start(ms)

    def show_page(self, i: int):
        self.stack.setCurrentIndex(i)
        self.nav.button(i).setChecked(True)
        if i == 2:
            self.data_panel.load(self.label)

    def _on_data_edited(self):
        self.label.rows = self.data_panel.rows()
        self._update_preview_vars()
        self._schedule_commit()

    # ---- theme / language
    def set_theme(self, name: str):
        self.theme = name if name in ("dark", "light") else "dark"
        self.settings.setValue("theme", self.theme)
        app = QApplication.instance()
        if app:
            app.setStyleSheet(stylesheet(self.theme))
        self.canvas.set_theme(qcolor(self.theme, "canvas"), qcolor(self.theme, "paper_edge"),
                              qcolor(self.theme, "muted"))
        for b in self.align_btns:
            b.setIcon(make_icon(b.property("kind"), colors(self.theme)["text"]))
        self.theme_btn.setText(("☀  " + _("Light theme")) if self.theme == "dark" else ("☾  " + _("Dark theme")))
        self._refresh_pill()

    def toggle_theme(self):
        self.set_theme("light" if self.theme == "dark" else "dark")
        if hasattr(self, "theme_box"):
            self.theme_box.setCurrentIndex(self.theme_box.findData(self.theme))

    def _set_language(self, i):
        self.settings.setValue("lang", self.lang_box.itemData(i))
        QMessageBox.information(self, _("Language"), _("Restart PrintX to apply the new language."))

    def _set_user_drivers(self, v: bool):
        self.settings.setValue("user_drivers", v)
        QMessageBox.information(self, _("Drivers"), _("Restart PrintX to apply this change."))

    def _open_driver_folder(self):
        d = drivers.user_driver_dir()
        d.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    def _refresh_pill(self):
        cur, st = self.service.current, self.service.last_status
        if cur and st and st.connected:
            bat = f" · 🔋 {st.battery}%" if st.battery is not None else ""
            self.status_printer.setText(f"● {cur.name}{bat}")
            self.status_printer.setObjectName("pillOk")
        else:
            self.status_printer.setText("○ " + _("Not connected"))
            self.status_printer.setObjectName("pillOff")
        self.status_printer.style().unpolish(self.status_printer)
        self.status_printer.style().polish(self.status_printer)

    def _act(self, text, slot, shortcut=None):
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(shortcut)
            a.setShortcutContext(Qt.WindowShortcut)
        a.triggered.connect(slot)
        self.addAction(a)
        return a

    def _build_actions(self):
        self._act(_("New"), self.new_label, QKeySequence.New)
        self._act(_("Open…"), self.open_dialog, QKeySequence.Open)
        self._act(_("Save"), self.save, QKeySequence.Save)
        self._act(_("Save as…"), self.save_as, QKeySequence.SaveAs)
        self.act_undo = self._act(_("Undo"), self.undo, QKeySequence.Undo)
        self.act_redo = self._act(_("Redo"), self.redo, QKeySequence.Redo)
        self._act(_("Duplicate"), self.duplicate, "Ctrl+D")
        self._act(_("Delete"), self.delete_selected, QKeySequence.Delete)
        self._act(_("Print…"), self.print_dialog, "Ctrl+P")
        self._act("zoom+", lambda: self.canvas.set_scale(self.canvas.scale * 1.25), "Ctrl+=")
        self._act("zoom-", lambda: self.canvas.set_scale(self.canvas.scale / 1.25), "Ctrl+-")
        self._act("fit", self.fit, "Ctrl+0")

    # ------------------------------------------------------------------ document
    def _load_label(self, label: Label, first=False, path: Path | None = None, extra=None):
        self.label = label
        self.path = path
        self.extra_labels = extra or []
        self.canvas.set_label(label)
        self.label_panel.set_label(label)
        self.props.set_element(None)
        self.history = History(label.dumps())
        self.dirty = False
        self._update_preview_vars()
        self._update_title()
        QTimer.singleShot(0, self.fit)

    def _update_title(self):
        name = self.path.name if self.path else self.label.name
        self.setWindowTitle(f"{'*' if self.dirty else ''}{name} - {APP_NAME}")
        self.status_size.setText(f"{self.label.width:g} × {self.label.height:g} mm · {self.label.dpi} dpi")

    def _update_preview_vars(self):
        rows = self.label.rows
        self.canvas.set_variables(rows[0] if rows and find_variables(self.label) else None)

    def fit(self):
        vp = self.scroll.viewport()
        self.canvas.fit(vp.width(), vp.height())

    def _schedule_commit(self):
        self._commit_timer.start()

    def _commit(self):
        if self.history.push(self.label.dumps()):
            self.dirty = True
            self._update_title()

    def _restore(self, snap: str | None):
        if snap is None:
            return
        sel = self.canvas.selected
        self.label = Label.from_dict(json.loads(snap))
        self.canvas.set_label(self.label)
        self.canvas.select(sel if sel < len(self.label.elements) else -1)
        self.label_panel.set_label(self.label)
        self._on_selection(self.canvas.selected)
        self._update_preview_vars()
        self.dirty = True
        self._update_title()

    def undo(self):
        self._commit_timer.stop(); self._commit()
        self._restore(self.history.undo())

    def redo(self):
        self._restore(self.history.redo())

    def new_label(self):
        if self._maybe_save():
            self._load_label(Label(name=_("Untitled"), dpi=self.label.dpi))

    def open_dialog(self):
        if not self._maybe_save():
            return
        path, _f = QFileDialog.getOpenFileName(self, _("Open…"), "", _("Label files (*.printx *.json)"))
        if path:
            self.open_path(path)

    def open_path(self, path: str):
        try:
            doc: Document = load_document(path)
        except Exception as e:
            QMessageBox.warning(self, _("Error"), f"{path}\n\n{e}")
            return
        is_payload = Path(path).suffix.lower() != ".printx"
        self._load_label(doc.label, path=None if is_payload else Path(path), extra=doc.extra_labels)
        if is_payload and not doc.label.rows:
            self.dirty = True
            self._update_title()
        if doc.auto_print:
            QTimer.singleShot(250, self.print_dialog)

    def open_external(self, path: str):
        """File sent by another program (Nexus). Replaces the current label and brings the window forward."""
        if self.dirty and not self._maybe_save():
            return
        self.open_path(path)
        self.setWindowState((self.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
        self.show()
        self.raise_()
        self.activateWindow()

    def save(self) -> bool:
        if self.path is None:
            return self.save_as()
        self.label.save(self.path)
        self.dirty = False
        self._update_title()
        return True

    def save_as(self) -> bool:
        path, _f = QFileDialog.getSaveFileName(self, _("Save as…"), self.label.name + ".printx", "*.printx")
        if not path:
            return False
        if not path.lower().endswith(".printx"):
            path += ".printx"
        self.path = Path(path)
        return self.save()

    def export_png(self):
        path, _f = QFileDialog.getSaveFileName(self, _("Export PNG…"), self.label.name + ".png", "PNG (*.png)")
        if path:
            rows = self.label.rows
            render_label(self.label, variables=rows[0] if rows else None).save(path, dpi=(self.label.dpi,) * 2)

    def _maybe_save(self) -> bool:
        self._commit_timer.stop(); self._commit()
        if not self.dirty:
            return True
        r = QMessageBox.question(self, _("Unsaved changes"), _("Save changes before closing?"),
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if r == QMessageBox.Save:
            return self.save()
        return r == QMessageBox.Discard

    def closeEvent(self, e):
        if not self._maybe_save():
            e.ignore()
            return
        if self.sysprinter:
            self.sysprinter.stop()
        self.service.shutdown()
        e.accept()

    # ------------------------------------------------------------------ editing
    def add_element(self, kind: str):
        el = Element.new(kind, self.label.width, self.label.height)
        if kind == "image":
            self.label.elements.append(el)
            self.canvas.refresh()
            self.canvas.select(len(self.label.elements) - 1)
            self.props.set_element(el)
            self.props._pick_image()
        else:
            self.label.elements.append(el)
            self.canvas.refresh()
            self.canvas.select(len(self.label.elements) - 1)
        self._update_preview_vars()
        self._commit()

    def delete_selected(self):
        idx = sorted(self.canvas.sel, reverse=True)
        if idx:
            for i in idx:
                del self.label.elements[i]
            self.canvas.select(-1)
            self.canvas.refresh()
            self._commit()

    def duplicate(self):
        new = []
        for i in list(self.canvas.sel):
            el = Element.from_dict(copy.deepcopy(self.label.elements[i].to_dict()))
            el.id = Element().id
            el.x += 2
            el.y += 2
            self.label.elements.append(el)
            new.append(len(self.label.elements) - 1)
        if new:
            self.canvas.refresh()
            self.canvas.set_selection(new)
            self._commit()

    def align(self, kind: str):
        """Align the selection to the label (one element) or to the selection box (several)."""
        els = [self.label.elements[i] for i in self.canvas.sel]
        if not els:
            self.toast(_("Select an element first."))
            return
        if kind in ("dist_h", "dist_v"):
            if len(els) < 3:
                self.toast(_("Select at least three elements to distribute them."))
                return
            alignmod.distribute(els, "h" if kind == "dist_h" else "v")
        else:
            bounds = (0.0, 0.0, self.label.width, self.label.height) if len(els) == 1 else alignmod.bbox(els)
            alignmod.align(els, kind, bounds)
        self.canvas.refresh()
        self.props.refresh_geometry()
        self._commit()

    def _toggle_grid(self, v: bool):
        self.canvas.show_grid = v
        self.canvas.update()

    def _on_selection(self, i: int):
        n = len(self.canvas.sel)
        self.sel_info.setText(f"{n} " + _("selected") if n > 1 else "")
        self.props.load_fonts()
        self.props.set_element(self.label.elements[i] if 0 <= i < len(self.label.elements) else None)

    def _on_props_edited(self):
        self.canvas.refresh()
        self._update_preview_vars()
        self._schedule_commit()

    def _on_label_changed(self):
        self.canvas.refresh()
        self._update_title()
        QTimer.singleShot(0, self.fit)
        self._schedule_commit()

    def edit_data(self):
        self.show_page(2)
        return
        dlg = DataDialog(self, self.label)
        if dlg.exec() == DataDialog.Accepted and dlg.table is not None:
            self.label.rows = dlg.rows()
            self._update_preview_vars()
            self._commit()
            self.toast(f"{len(self.label.rows)} " + _("label(s)"), 4000)

    # ------------------------------------------------------------------ printers
    def scan(self):
        self.printers.set_scanning(True)
        self.service.scan()

    def connect_printer(self, info):
        self.printers.set_connecting(info)
        self.service.connect(info)

    # ------------------------------------------------------------------ system printer
    def _toggle_sys_printer(self, on: bool):
        self.settings.setValue("sys_printer", on)
        if on and self.sysprinter is None:
            sp = sysprinter.SystemPrinter(
                lambda pages, copies, name: self.bridge.event.emit("sys_job", (pages, copies, name)),
                port=self._sys_port)
            if sp.start():
                self.sysprinter = sp
            else:
                self.toast(_("System printer could not start: ") + sp.last_error, 8000)
        elif not on and self.sysprinter is not None:
            self.sysprinter.stop()
            self.sysprinter = None
        self._update_sys_ui()

    def _update_sys_ui(self):
        url = self.sysprinter.url if getattr(self, "sysprinter", None) else ""
        self.sys_url.setText(url or "-")
        self.sys_add.setEnabled(bool(url))
        self.sys_mode.setEnabled(bool(url))

    def _add_sys_printer(self):
        if not self.sysprinter:
            return
        self.toast(_("Adding the printer…"), 3000)
        QApplication.processEvents()
        ok, msg = sysprinter.add_to_system(self.sysprinter.url, "Sayrin PrintX")
        if ok:
            QMessageBox.information(self, _("System printer"), _("The Sayrin PrintX printer was added."))
        else:
            text = _("The printer could not be added automatically. Please add it by hand (steps below the button).")
            QMessageBox.warning(self, _("System printer"), text + ("\n\n" + msg if msg else ""))

    def _on_sys_job(self, pages: list, copies: int, name: str):
        """Pages printed from another program arrive here (GUI thread)."""
        mode = self.sys_mode.currentData()
        if mode == "print" and self.service.current is not None and not any(page_looks_clipped(i) for i in pages):
            caps = self.service.caps()
            imgs = []
            for im in pages:
                if caps and caps.dpi != 300:
                    f = caps.dpi / 300
                    im = im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))))
                imgs.append(im)
            opts = PrintOptions(density=int(self.settings.value("density", 3)), copies=copies,
                                flip=self.settings.value("flip", "false") in (True, "true"))
            self._print_error_dialog = True
            self.toast(f"{name}: {len(imgs) * copies} " + _("label(s)") + " - " + _("Printing…"))
            self.service.print_images(imgs, opts)
            return
        clipped = any(page_looks_clipped(im) for im in pages)
        if mode == "print" and not clipped:
            self.toast(_("No printer connected - the pages were opened in the editor."), 6000)
        import io as _io
        labels = []
        for k, im in enumerate(pages[:200]):
            buf = _io.BytesIO()
            im.convert("L").save(buf, "PNG", dpi=(300, 300))
            labels.append(label_from_image(buf.getvalue(), 300, f"{name} {k + 1}" if len(pages) > 1 else name))
        if not labels or (self.dirty and not self._maybe_save()):
            return
        self._load_label(labels[0], extra=labels[1:])
        self.dirty = True
        self._update_title()
        self.show_page(0)
        self.setWindowState((self.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
        self.show()
        self.raise_()
        self.activateWindow()
        if clipped:
            QMessageBox.warning(self, _("System printer"), _(
                "The page looks cut off at the edge: the paper size chosen in the other program does not match "
                "its label. Choose the same size and orientation there (for example 40 x 12 mm landscape)."))
        else:
            self.toast(f"{name}: {len(labels)} " + _("label(s)"), 4000)

    def _on_event(self, kind: str, payload):
        if kind == "sys_job":
            self._on_sys_job(*payload)
            return
        if kind == "fonts_ready":
            self.props.load_fonts()
        elif kind == "scan_done":
            self.printers.set_scanning(False)
            self.printers.set_printers(payload)
            if self._autoconnect and self.auto_chk.isChecked():
                for info in payload:
                    if info.key == self._autoconnect and self.service.current is None:
                        self.connect_printer(info)
                self._autoconnect = ""
        elif kind == "connected":
            info, st = payload
            caps = self.service.caps()
            self.printers.set_connected(info, st, caps.experimental if caps else False)
            self.settings.setValue("last_printer", info.key)
            self._set_printer_status_text()
            if caps and caps.dpi != self.label.dpi:
                self.label.dpi = caps.dpi
                self.canvas.refresh()
                self._update_title()
                self.toast(_("Label size was set to the printer's resolution: {dpi} dpi").format(
                    dpi=caps.dpi), 5000)
        elif kind == "status":
            self.printers.set_status(payload[1])
            self._set_printer_status_text()
        elif kind == "disconnected":
            self.printers.set_disconnected()
            self._set_printer_status_text()
        elif kind == "progress":
            done, total = payload
            self.progress.show()
            self.progress.setRange(0, total)
            self.progress.setValue(done)
        elif kind == "print_done":
            self.progress.hide()
            self.toast(_("Printed."), 5000)
        elif kind == "error":
            self.progress.hide()
            self.printers.set_scanning(False)
            self.toast(str(payload), 8000)
            if self._print_error_dialog:
                self._print_error_dialog = False
                QMessageBox.warning(self, _("Error"), str(payload))
            elif self.service.current is None and not self.printers.infos:
                pass

    def _set_printer_status_text(self):
        self._refresh_pill()

    def print_dialog(self):
        self._commit_timer.stop(); self._commit()
        cur = self.service.current
        if cur is None:
            QMessageBox.information(self, _("Print"),
                                    _("No printer connected. Connect a printer in the Printers panel."))
            return
        caps = self.service.caps()
        rows = self.label.rows if find_variables(self.label) else []
        scopes = [("current", _("This label"))]
        if rows:
            scopes.append(("rows", f"{_('All data rows')} ({len(rows)})"))
        if self.extra_labels:
            scopes.append(("imported", f"{_('All imported labels')} ({len(self.extra_labels) + 1})"))
        warn = ""
        if min(self.label.width, self.label.height) > caps.width_mm + 0.6:
            warn = _("Label is wider than the print head of this printer.")
        elif caps.experimental:
            warn = _("Experimental driver: not verified on real hardware.")
        density = int(self.settings.value("density", 3))
        flip = self.settings.value("flip", "false") in (True, "true")
        preview = render_label(self.label, dpi=caps.dpi, variables=rows[0] if rows else None)
        st = self.service.last_status
        bat = f"  ·  🔋 {st.battery}%" if st and st.battery is not None else ""
        dlg = PrintDialog(self, f"{cur.name}{bat}", preview, scopes, density, flip, warn)
        if dlg.exec() != PrintDialog.Accepted:
            return
        opts: PrintOptions = dlg.options()
        self.settings.setValue("density", opts.density)
        self.settings.setValue("flip", opts.flip)
        scope = dlg.scope()
        if scope == "rows":
            images = [render_label(self.label, dpi=caps.dpi, variables=r) for r in rows]
        elif scope == "imported":
            images = [render_label(lab, dpi=caps.dpi) for lab in [self.label] + self.extra_labels]
        else:
            images = [render_label(self.label, dpi=caps.dpi, variables=rows[0] if rows else None)]
        self._print_error_dialog = True
        self.toast(_("Printing…"))
        self.service.print_images(images, opts)

    def about(self):
        from .. import AUTHOR, EMAIL, LICENSE, WEBSITE
        names = ", ".join(sorted(drivers.DRIVERS))
        errs = ("<br><br>" + "<br>".join(drivers.LOAD_ERRORS)) if drivers.LOAD_ERRORS else ""
        QMessageBox.about(self, APP_NAME, f"<b>{APP_NAME}</b> {__version__}<br>"
                          f"{_('Open-source label editor and printer manager.')}<br><br>"
                          f"© 2026 {AUTHOR} · <a href='{WEBSITE}'>sayrin.com</a> · "
                          f"<a href='mailto:{EMAIL}'>{EMAIL}</a><br>{LICENSE} License"
                          f"<br><br>{_('Drivers loaded')}: {names}{errs}")
