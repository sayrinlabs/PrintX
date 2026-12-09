# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Entry point:  python -m printx   |   printx [--open FILE] [--lang tr|en]"""
from __future__ import annotations

import argparse
import os
import sys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="printx", description="Sayrin PrintX - label editor and printer manager")
    ap.add_argument("file", nargs="?", help="label (.printx) or payload (.json) to open")
    ap.add_argument("--open", dest="open_file", help="same as FILE (used by other programs)")
    ap.add_argument("--lang", help="interface language (en, tr)")
    ap.add_argument("--no-scan", action="store_true", help="do not scan for printers at start-up")
    args = ap.parse_args(argv)
    target = os.path.abspath(args.open_file or args.file) if (args.open_file or args.file) else None

    from . import i18n
    if args.lang:
        i18n.set_language(args.lang)

    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    app.setApplicationName("PrintX")
    app.setOrganizationName("Sayrin")
    app.setStyle("Fusion")
    if not args.lang:
        from PySide6.QtCore import QSettings
        saved = QSettings("Sayrin", "PrintX").value("lang", "", str)
        if saved:
            i18n.set_language(saved)

    from . import ipc
    if target and ipc.forward(target):               # another window is already open: hand over and quit
        return 0

    from . import drivers
    from PySide6.QtCore import QSettings
    drivers.load_all(allow_user=QSettings("Sayrin", "PrintX").value("user_drivers", "false") in (True, "true"))
    from .ui.main_window import MainWindow
    win = MainWindow(scan_on_start=not (args.no_scan or os.environ.get("PRINTX_NO_SCAN")))
    server = ipc.IpcServer(win)
    server.fileReceived.connect(win.open_external)
    win.show()
    if target:
        win.open_path(target)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
