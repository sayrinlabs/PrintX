# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
import os
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["PRINTX_LANG"] = "en"
import json, time
import pytest
from PySide6.QtCore import QPointF, Qt, QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from printx import drivers
from printx.drivers.base import PrinterCaps, PrinterDriver, PrinterInfo, PrinterStatus
from printx.core.model import Label


class FakeBLE(PrinterDriver):
    id, title = "fake", "Fake BLE"
    prints = []
    async def scan(self, timeout=6):
        return [PrinterInfo("fake", "AA:BB", "D11_H-A000000001", model="D11_H", rssi=-52),
                PrinterInfo("fake", "CC:DD", "D110_M-0042", model="D110", rssi=-71)]
    def caps(self, info): return PrinterCaps(300, 142, 12.0)
    async def connect(self, info, on_disconnect=None): return await self.status()
    async def status(self): return PrinterStatus(True, battery=25, battery_steps=(1, 4))
    def prepare(self, img, caps, opts): return img
    async def print(self, images, opts, progress=None):
        FakeBLE.prints.append((len(images), opts.density))
        if progress: progress(len(images), len(images))


def _move(widget, pos):
    """Deliver a mouse-move with the left button held. QTest.mouseMove moves the real cursor, which is
    unreliable on Windows CI, so the event is sent straight to the widget."""
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    local = QPointF(pos)
    ev = QMouseEvent(QEvent.MouseMove, local, QPointF(widget.mapToGlobal(pos)),
                     Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
    QApplication.sendEvent(widget, ev)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def wait(app, cond, t=5):
    end = time.time() + t
    while time.time() < end and not cond():
        app.processEvents(); time.sleep(0.02)
    return cond()


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings
    QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, str(tmp_path))
    drivers.load_all()
    drivers.DRIVERS.pop("niimbot"); drivers.DRIVERS["fake"] = FakeBLE
    from printx.ui.main_window import MainWindow
    w = MainWindow(scan_on_start=False, system_printer=False)
    w.show(); app.processEvents()
    yield w
    w._maybe_save = lambda: True
    w.close()


def test_add_edit_undo(app, win):
    win.add_element("text"); win.add_element("qr")
    assert len(win.label.elements) == 2 and win.canvas.selected == 1
    win.props.data.setText("HELLO"); app.processEvents()
    assert win.label.elements[1].data == "HELLO"
    win.delete_selected()
    assert len(win.label.elements) == 1
    win.undo(); assert len(win.label.elements) == 2
    win.redo(); assert len(win.label.elements) == 1


def test_mouse_move_and_resize(app, win):
    win.add_element("rect")
    el = win.label.elements[0]
    r = win.canvas._rect(el); c = r.center()
    x0, y0 = el.x, el.y
    QTest.mousePress(win.canvas, Qt.LeftButton, Qt.NoModifier, c.toPoint())
    _move(win.canvas, QPoint(int(c.x()) + 40, int(c.y()) + 8))
    QTest.mouseRelease(win.canvas, Qt.LeftButton, Qt.NoModifier, QPoint(int(c.x()) + 40, int(c.y()) + 8))
    assert el.x > x0 and el.y >= y0
    w0 = el.w
    h = win.canvas._handles(win.canvas._rect(el))[3]           # east handle
    p = h.center().toPoint()
    QTest.mousePress(win.canvas, Qt.LeftButton, Qt.NoModifier, p)
    _move(win.canvas, QPoint(p.x() + 24, p.y()))
    QTest.mouseRelease(win.canvas, Qt.LeftButton, Qt.NoModifier, QPoint(p.x() + 24, p.y()))
    assert el.w > w0


def test_printer_flow_and_batch_print(app, win):
    win.scan()
    assert wait(app, lambda: len(win.printers.infos) == 3)      # virtual + 2 fake
    win.printers.list.setCurrentRow([i.key for i in win.printers.infos].index("fake:AA:BB"))
    win.connect_printer(win.printers.selected_info())
    assert wait(app, lambda: win.printers.connected_key == "fake:AA:BB")
    assert win.printers.bar.value() == 25
    assert "25%" in win.status_printer.text()
    t = win.canvas.label.elements
    win.add_element("text"); win.label.elements[0].text = "{{kod}}"
    win.label.rows = [{"kod": "A"}, {"kod": "B"}, {"kod": "C"}]
    from printx.ui import main_window as mw
    class FakeDlg:
        Accepted = 1
        def __init__(self, *a, **k): self.scopes = a[3]
        def exec(self): return 1
        def options(self):
            from printx.drivers.base import PrintOptions
            return PrintOptions(density=4, copies=2)
        def scope(self): return "rows"
    mw.PrintDialog = FakeDlg
    FakeBLE.prints.clear()
    win.print_dialog()
    assert wait(app, lambda: FakeBLE.prints)
    assert FakeBLE.prints[0] == (6, 4)                          # 3 rows x 2 copies


def test_external_payload_and_images(app, win, tmp_path):
    import base64, io
    from PIL import Image
    buf = io.BytesIO(); Image.new("L", (472, 142), 0).save(buf, "PNG")
    p = tmp_path / "p.json"
    p.write_text(json.dumps({"images": [base64.b64encode(buf.getvalue()).decode()] * 3, "dpi": 300}))
    win.open_external(str(p))
    assert win.label.width == pytest.approx(40, abs=0.1) and len(win.extra_labels) == 2
    p.write_text(json.dumps({"label": Label(width=30, height=12).to_dict(), "rows": [{"a": "1"}]}))
    win._maybe_save = lambda: True
    win.open_external(str(p))
    assert win.label.width == 30 and win.label.rows == [{"a": "1"}]


def test_ipc_roundtrip(app, tmp_path):
    """`printx --open FILE` from a second process hands FILE to the running window."""
    import subprocess, sys
    from pathlib import Path
    from printx import ipc
    got = []
    s = ipc.IpcServer(); s.fileReceived.connect(got.append)
    assert s.ok, s.server.errorString()
    root = str(Path(__file__).resolve().parent.parent)
    code = ("import sys; sys.path.insert(0, sys.argv[1]);"
            "from PySide6.QtCore import QCoreApplication; a = QCoreApplication([]);"
            "from printx import ipc; print(ipc.forward(sys.argv[2], 5000))")
    p = subprocess.Popen([sys.executable, "-c", code, root, "C:/x/a b.json"], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True)
    ok = wait(app, lambda: got or p.poll() is not None and not (app.processEvents() or False) and got, 15)
    wait(app, lambda: got, 3)
    out, err = p.communicate(timeout=15)
    s.server.close()
    s.deleteLater()
    app.processEvents()
    assert got == ["C:/x/a b.json"], f"sender said {out.strip()!r} {err.strip()[-300:]!r}"


# ---------------------------------------------------------------- guides, alignment, multi-select
def _press_move_release(canvas, start, end, mods=Qt.NoModifier):
    QTest.mousePress(canvas, Qt.LeftButton, mods, start)
    _move(canvas, end)
    QTest.mouseRelease(canvas, Qt.LeftButton, mods, end)


def test_guides_from_ruler_and_delete(app, win):
    c = win.canvas
    lr = c._label_rect()
    start = QPoint(int(lr.left() + 40), int(lr.top() - 10))        # on the top ruler
    end = QPoint(start.x(), int(lr.top() + 3 * c.scale))
    _press_move_release(c, start, end)
    assert len(win.label.guides) == 1 and win.label.guides[0]["o"] == "h"
    assert win.label.guides[0]["p"] == pytest.approx(3.0, abs=0.5)
    vstart = QPoint(int(lr.left() - 10), int(lr.top() + 20))        # left ruler -> vertical guide
    _press_move_release(c, vstart, QPoint(int(lr.left() + 10 * c.scale), vstart.y()))
    assert [g["o"] for g in win.label.guides] == ["h", "v"]
    y = int(lr.top() + win.label.guides[0]["p"] * c.scale)         # drag the horizontal guide back out
    _press_move_release(c, QPoint(int(lr.left() + 60), y), QPoint(int(lr.left() + 60), int(lr.top() - 12)))
    assert [g["o"] for g in win.label.guides] == ["v"]
    win.canvas.clear_guides(); assert win.label.guides == []


def test_smart_snap_to_label_centre_and_guide(app, win):
    win.add_element("rect")
    c = win.canvas; el = win.label.elements[0]
    el.x, el.y, el.w, el.h = 3, 2, 10, 4
    c.set_scale(10)                     # fixed zoom: snap distance is 7 px = 0.7 mm whatever the window size
    c.refresh()
    r = c._rect(el); p0 = r.center().toPoint()
    target_x = (win.label.width - el.w) / 2 - 0.25                  # 0.25 mm short of centred
    p1 = QPoint(p0.x() + int(round((target_x - el.x) * c.scale)), p0.y())
    QTest.mousePress(c, Qt.LeftButton, Qt.NoModifier, p0)
    _move(c, p1)
    assert ("v", win.label.width / 2) in c._smart_lines              # magenta guide shown while dragging
    QTest.mouseRelease(c, Qt.LeftButton, Qt.NoModifier, p1)
    assert el.x == pytest.approx(15.0)
    # snap to a user guide
    win.label.guides.append({"o": "v", "p": 6.0}); c.refresh()
    r = c._rect(el); p0 = r.center().toPoint()
    p1 = QPoint(p0.x() - int(round((el.x - 6.2) * c.scale)), p0.y())
    _press_move_release(c, p0, p1)
    assert el.x == pytest.approx(6.0)
    # Alt disables snapping
    win.label.guides.clear(); c.smart = True; el.x = 3.0; c.refresh()
    r = c._rect(el); p0 = r.center().toPoint()
    QTest.mousePress(c, Qt.LeftButton, Qt.NoModifier, p0)
    _move(c, QPoint(p0.x() + 1, p0.y()))
    QTest.mouseRelease(c, Qt.LeftButton, Qt.NoModifier, QPoint(p0.x() + 1, p0.y()))


def test_multiselect_align_distribute(app, win):
    for k in range(3):
        win.add_element("rect")
    els = win.label.elements
    for e, (x, y, w) in zip(els, [(1, 1, 4), (9, 3, 6), (30, 5, 8)]):
        e.x, e.y, e.w, e.h = x, y, w, 3
    win.canvas.refresh()
    win.canvas.select_all()
    assert win.canvas.sel == [0, 1, 2] and "3" in win.sel_info.text()
    win.align("dist_h")
    g1 = els[1].x - (els[0].x + els[0].w); g2 = els[2].x - (els[1].x + els[1].w)
    assert g1 == pytest.approx(g2)
    win.align("top"); assert {e.y for e in els} == {1}                # aligned to the selection box
    win.align("hcenter")                                              # centred on the selection box
    win.canvas.select(1); win.align("hcenter")                        # single element: centred on the label
    assert els[1].x + els[1].w / 2 == pytest.approx(win.label.width / 2)
    win.canvas.select_all(); win.duplicate(); assert len(els) == 6 and win.canvas.sel == [3, 4, 5]
    win.delete_selected(); assert len(els) == 3
    win.canvas.select(-1); win.align("left")                          # nothing selected: friendly no-op


def test_marquee_and_shift_click(app, win):
    for k in range(3):
        win.add_element("rect")
    els = win.label.elements
    for e, x in zip(els, (1, 14, 27)):
        e.x, e.y, e.w, e.h = x, 3, 8, 6
    c = win.canvas; c.refresh(); c.select(-1)
    lr = c._label_rect()
    a = QPoint(int(lr.left() + 0.2 * c.scale), int(lr.bottom() - 1))                 # empty area, bottom-left
    b = QPoint(int(lr.left() + 23 * c.scale), int(lr.top() + 1))                     # covers first two
    _press_move_release(c, a, b)
    assert c.sel == [0, 1]
    third = c._rect(els[2]).center().toPoint()
    QTest.mouseClick(c, Qt.LeftButton, Qt.ShiftModifier, third)
    assert c.sel == [0, 1, 2]
    QTest.mouseClick(c, Qt.LeftButton, Qt.ShiftModifier, c._rect(els[0]).center().toPoint())
    assert c.sel == [1, 2]
    # dragging a multi-selection moves all of it
    x1, x2 = els[1].x, els[2].x
    p0 = c._rect(els[1]).center().toPoint()
    _press_move_release(c, p0, QPoint(p0.x() - int(2 * c.scale), p0.y()))
    assert els[1].x < x1 and els[2].x < x2 and (els[2].x - els[1].x) == pytest.approx(x2 - x1)


# ---------------------------------------------------------------- system printer end to end
def test_system_printer_opens_pages_in_editor_and_prints(app, tmp_path):
    import struct, http.client
    from PySide6.QtCore import QSettings
    QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, str(tmp_path))
    from test_sysprinter import pwg, request, sample
    from PIL import Image
    from printx import sysprinter as SP
    drivers.load_all(); drivers.DRIVERS.pop("niimbot"); drivers.DRIVERS["fake"] = FakeBLE
    from printx.ui.main_window import MainWindow
    w = MainWindow(scan_on_start=False, system_printer=True, system_printer_port=0)
    w.show(); app.processEvents()
    try:
        assert w.sysprinter and w.sysprinter.port and w.sys_url.text().startswith("http://127.0.0.1:")
        def send(pages, copies=1):
            c = http.client.HTTPConnection("127.0.0.1", w.sysprinter.port, timeout=10)
            attrs = SP.attr(SP.NAME, "job-name", "Report") + b"\x02" + SP.attr(SP.INT, "copies", copies)
            c.request("POST", SP.PATH, body=request(SP.OP_PRINT_JOB, attrs, pwg(pages)),
                      headers={"Content-Type": "application/ipp"})
            r = c.getresponse(); r.read(); c.close()
        # 1) editor mode: two pages -> label + one extra label
        send([sample(), sample()])
        assert wait(app, lambda: w.label.name.startswith("Report"))
        assert w.label.width == pytest.approx(12.02, abs=0.05) and len(w.extra_labels) == 1
        # 2) print mode with a connected printer
        w._maybe_save = lambda: True
        w.sys_mode.setCurrentIndex(w.sys_mode.findData("print"))
        w.scan(); assert wait(app, lambda: len(w.printers.infos) >= 2)
        info = [i for i in w.printers.infos if i.driver == "fake"][0]
        w.connect_printer(info); assert wait(app, lambda: w.service.current is not None)
        FakeBLE.prints.clear()
        send([sample()], copies=2)
        assert wait(app, lambda: FakeBLE.prints) and FakeBLE.prints[0][0] == 2
        # 3) a clipped page (wrong paper size in the sending program) is not printed blindly
        from PIL import ImageDraw as _D
        cut = Image.new("L", (142, 472), 255); _D.Draw(cut).rectangle((40, 20, 141, 120), fill=0)
        from PySide6.QtWidgets import QMessageBox
        warned = []
        orig = QMessageBox.warning
        QMessageBox.warning = staticmethod(lambda *a, **k: warned.append(a))
        try:
            FakeBLE.prints.clear()
            send([cut])
            assert wait(app, lambda: warned)
            assert FakeBLE.prints == []
        finally:
            QMessageBox.warning = orig
        # 4) turning it off closes the port
        port = w.sysprinter.port
        w.sys_chk.setChecked(False)
        assert w.sysprinter is None and w.sys_url.text() == "-"
        assert SP.port_free(port)
    finally:
        w._maybe_save = lambda: True
        w.close()
