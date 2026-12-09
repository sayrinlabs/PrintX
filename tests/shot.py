# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["PRINTX_LANG"] = sys.argv[2] if len(sys.argv) > 2 else "en"
sys.path.insert(0, "tests")
from test_gui import FakeBLE, wait
from PySide6.QtWidgets import QApplication
from printx import drivers
from printx.core.model import Element, Label
from printx import i18n; i18n.set_language(sys.argv[2] if len(sys.argv) > 2 else "en")
app = QApplication([]); app.setStyle("Fusion")
drivers.load_all(); drivers.DRIVERS.pop("niimbot"); drivers.DRIVERS["fake"] = FakeBLE
from printx.ui.main_window import MainWindow
w = MainWindow(scan_on_start=False, system_printer=bool(os.environ.get('SHOT_SYS')), system_printer_port=0); w.resize(1180, 700); w.show()
lab = Label(name="Demo label", width=40, height=12)
q = Element.new("qr", 40, 12); q.x, q.y, q.w, q.h, q.data = 1, 1, 10, 10, "{{kod}}"
t = Element.new("text", 40, 12); t.x, t.y, t.w, t.h, t.text, t.bold, t.size = 12.5, 0.8, 26, 5.4, "{{kod}}", True, 14
b = Element.new("barcode", 40, 12); b.x, b.y, b.w, b.h, b.data = 12.5, 6.4, 26, 5, "{{no}}"
lab.elements = [q, t, b]; lab.rows = [{"kod": "ABC-001", "no": "1234567890"}, {"kod": "ABC-002", "no": "99"}]
w._load_label(lab); w.canvas.select(1)
w.scan(); wait(app, lambda: len(w.printers.infos) == 3)
w.printers.list.setCurrentRow([i.key for i in w.printers.infos].index("fake:AA:BB"))
w.connect_printer(w.printers.selected_info()); wait(app, lambda: w.printers.connected_key)
for _ in range(15): app.processEvents(); time.sleep(0.05)
w.fit(); app.processEvents()
page = int(sys.argv[3]) if len(sys.argv) > 3 else 0
if len(sys.argv) > 4: w.set_theme(sys.argv[4])
if os.environ.get("SHOT_GUIDES"):
    lab.guides = [{"o": "v", "p": 12.0}, {"o": "h", "p": 6.0}]; w.grid_btn.setChecked(True)
    w.canvas.set_selection([0, 2]); w.canvas.refresh()
    from PySide6.QtCore import QPointF
    w.canvas._smart_lines = [("v", 20.0)]; w.canvas._hover = QPointF(w.canvas._label_rect().left() + 120, w.canvas._label_rect().top() + 40)
w.show_page(page); app.processEvents(); time.sleep(0.2); app.processEvents(); w.fit(); app.processEvents()
w.grab().save(sys.argv[1])
w._maybe_save = lambda: True; w.close()
