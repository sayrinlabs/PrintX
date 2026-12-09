# Changelog

## 0.0.8
- macOS: labels printed over Bluetooth no longer come out cut off. macOS sent the image rows faster than the
  printer could take them; rows are now sent as acknowledged writes on macOS (a little slower, nothing lost).
  `PRINTX_BLE_PACED=1` / `0` forces this on or off on any system.
- README: how to open the app the first time on current macOS (Privacy & Security > Open Anyway).
- Licence headers on the test files.

## 0.0.7
- Offline packages (Windows, Linux, macOS): a portable Python 3.12 with every library already installed
  (PySide6, Pillow, qrcode, python-barcode, bleak incl. the Windows Bluetooth parts) and the PrintX source
  code as plain .py files. No internet and no Python needed on the target computer.
- Windows offline install `Kur.cmd`: per-user install without admin rights, desktop + Start menu shortcuts,
  .printx files; installs over an older version; `Kaldir.cmd` uninstalls. Linux/macOS: `install.sh`.
- `requirements-offline.txt` pins the bundled library versions; `tools/build_offline.py` builds the packages
  (cross-builds with uv); GitHub Actions adds them to every release.

## 0.0.6
- Real installers: Windows setup (Program Files, Start menu, desktop icon, .printx file association,
  optional start with Windows, uninstaller that also removes the system printer), macOS .dmg (drag to
  Applications, Bluetooth permission text), Linux AppImage plus a one-command menu installer.
- New versions install over old ones (fixed Windows AppId; settings live outside the program folder).
- GitHub Actions builds all installers for every `v*` tag and publishes them with SHA256 checksums.
- Fixed frozen builds (PyInstaller) failing to start because of the relative-import entry point.
- `tools/make_icons.py` turns `icon.png` into the Windows and macOS icons.

## 0.0.5
- System printer: every label size is offered in both orientations (40 x 12 and 12 x 40 ...) plus a free
  custom size range, so a 40 x 12 mm landscape label from another program is no longer cut to 12 mm.
- Default paper is now 40 x 12 mm landscape.
- Pages that look cut off at the edge are not printed blindly: PrintX opens them and explains the cause.
- After updating, remove and re-add the "Sayrin PrintX" printer in Windows so it reads the new sizes.

## 0.0.4
- System printer: PrintX now shows up as a "Sayrin PrintX" printer, so any program can print to it
  (Word, PDF readers, Excel, browsers). Pages open in the editor or print directly (setting).
- "Add to this computer" button (Windows: Add-Printer / printui, macOS/Linux: lpadmin) and manual steps.
- The system printer only accepts connections from this computer.

## 0.0.3
- License changed to Apache-2.0 with a NOTICE file: forks and redistributions must credit Sayrin Labs.
- Author / contact: Sayrin Labs, info@sayrin.com (About screen, package metadata, source headers).
- Safer file loading: size limits for .printx / payload files, element, text, row and image limits,
  invalid numbers and values are corrected, oversized images ("decompression bombs") are refused.
- Drivers from the drivers folder run Python code, so they are now off by default and must be enabled
  in Settings. Installed (pip) driver packages still load.
- SECURITY.md; release builds publish SHA256 checksums.
- Removed the developer's printer serial number from tests and screenshots.

## 0.0.2
- Editor: rulers (mm), user guides dragged out of the rulers, smart snapping guides, optional grid.
- Editor: multi-select (Shift/Ctrl-click, rubber band, Ctrl+A); move, duplicate and delete several elements.
- Editor: align to label or to the selection; distribute horizontally / vertically.
- Guides are saved inside the label file.

## 0.0.1
- First version: label editor, Niimbot D11-H driver with live battery, batch printing, Nexus hand-over,
  driver plug-in system, Nexus-style interface, easy Windows installer.
