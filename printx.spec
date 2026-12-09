# -*- mode: python ; coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
# PyInstaller build for Windows (PrintX.exe), macOS (Sayrin PrintX.app) and Linux (PrintX).
#   pyinstaller --noconfirm printx.spec
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH)
VERSION = re.search(r'__version__\s*=\s*"([^"]+)"', (ROOT / "printx" / "__init__.py").read_text()).group(1)
ICON = {"win32": "printx/assets/icon.ico", "darwin": "printx/assets/icon.icns"}.get(sys.platform)

a = Analysis(
    ["printx_launcher.py"],
    pathex=[str(ROOT)],
    datas=[("printx/assets", "printx/assets"), ("LICENSE", "."), ("NOTICE", ".")] + collect_data_files("barcode"),
    hiddenimports=collect_submodules("bleak") + collect_submodules("printx"),
    excludes=["tkinter", "matplotlib", "numpy", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="PrintX", console=False, icon=ICON,
          version=None)
coll = COLLECT(exe, a.binaries, a.datas, name="PrintX")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Sayrin PrintX.app",
        icon=ICON,
        bundle_identifier="com.sayrin.printx",
        version=VERSION,
        info_plist={
            "CFBundleName": "Sayrin PrintX",
            "CFBundleDisplayName": "Sayrin PrintX",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHumanReadableCopyright": "© 2026 Sayrin Labs · info@sayrin.com",
            "NSBluetoothAlwaysUsageDescription": "PrintX connects to Bluetooth label printers.",
            "NSBluetoothPeripheralUsageDescription": "PrintX connects to Bluetooth label printers.",
            "NSHighResolutionCapable": True,
            "CFBundleDocumentTypes": [{
                "CFBundleTypeName": "PrintX label",
                "CFBundleTypeRole": "Editor",
                "LSHandlerRank": "Owner",
                "CFBundleTypeExtensions": ["printx"],
            }],
        },
    )
