# Sayrin PrintX

Open-source label editor and Bluetooth label-printer manager for **Windows, macOS and Linux**.
Many small label printers have no desktop driver at all (only a phone app). PrintX gives them one:
design labels on your computer, see live printer status (battery), and print.

![screenshot](docs/screenshot.png)

The interface follows the look of Sayrin Nexus (dark green, light theme available).

* Editor: text, QR codes, barcodes (Code 128, Code 39, EAN-13, EAN-8, UPC-A), images, lines, rectangles;
  drag, resize, rotate; undo/redo; what you see is exactly what prints.
* Guides and alignment: rulers in mm, drag guides out of the rulers, smart snapping to label edges/centre,
  other elements and guides (hold Alt to disable), optional grid, multi-select (Shift-click or drag a box),
  align left/centre/right/top/middle/bottom, distribute evenly.
* Printers panel: Bluetooth scan, connect, **live battery level**.
* **System printer:** while PrintX runs, a "Sayrin PrintX" printer is available to every program
  (Word, PDF readers, Excel, browsers). Printed pages open in the editor or go straight to the label printer.
* Batch printing: use `{{variable}}` in texts, fill a table or import a CSV, print every row.
* Driver system: each printer brand is a small plug-in; add yours without touching the app
  ([docs/DRIVERS.md](docs/DRIVERS.md)).
* Other programs can open PrintX with a label and data ([examples/nexus_send.py](examples/nexus_send.py)).
* Interface languages: English, Türkçe (more welcome: `printx/i18n.py`).

## Supported printers

| Printer | Status |
|---|---|
| Niimbot D11-H (300 dpi, 12 mm) | verified on real hardware |
| Niimbot D11 / D110 | experimental (same protocol, not verified) |
| Virtual printer (PNG files) | for testing without hardware |

Other Niimbot models (B1, B21, ...) use a different print sequence and are not included yet - contributions welcome.

## Install

Download from the **[Releases](../../releases)** page (each file is listed in `SHA256SUMS.txt`):

| System | File | How |
|---|---|---|
| Windows 10/11 | `PrintX-Setup-x.y.z.exe` | run it - installs to Program Files, Start menu, desktop icon, `.printx` files, uninstaller. A newer setup installs over an older one; settings are kept. |
| macOS 14+ (Apple silicon) | `PrintX-x.y.z-macOS.dmg` | open it and drag **Sayrin PrintX** to **Applications**. The app is not notarised yet: the first time macOS blocks it - open *System Settings > Privacy & Security* and press **Open Anyway** (or run `xattr -dr com.apple.quarantine "/Applications/Sayrin PrintX.app"`). Allow Bluetooth when asked. |
| Linux (x86-64) | `Sayrin_PrintX-x.y.z-x86_64.AppImage` | make it executable and double-click. For a menu entry: `./install-printx-linux.sh Sayrin_PrintX-*.AppImage` |

**No internet on the target computer?** Use `PrintX-x.y.z-windows-offline.zip` (also `-linux-` and `-macos-`):
it contains its own Python with every library already installed and the PrintX source as plain `.py` files
(not compiled). Unzip it and run `Kur.cmd` (Windows, no admin needed) or `./install.sh` (Linux/macOS), or
start it straight from the folder with `PrintX.cmd` / `./printx.sh`. Build it yourself with
`python tools/build_offline.py windows|linux|macos` (needs internet once, and `uv` to build for another system).

Close the phone app first - a printer can only be connected to one device at a time.
Bluetooth: Windows 10+, macOS 14+ (allow Bluetooth when asked), Linux with BlueZ.

### Run from source

```bash
pip install -r requirements.txt      # Python 3.10-3.13
python -m printx
```

Windows shortcut without a build: double-click `Kur-Windows.bat` (creates a desktop icon).

### Build the installers yourself

```bash
pip install -e ".[dev]"
pyinstaller --noconfirm printx.spec
# Windows:  Kurulum-Olustur-Windows.bat     (or: iscc /DAppVersion=x.y.z installer\windows\PrintX.iss)
# macOS:    bash installer/macos/build_dmg.sh
# Linux:    bash installer/linux/build_appimage.sh
```

Pushing a tag such as `v0.0.6` makes GitHub Actions build all three installers and publish them as a release.
To change the logo, replace `printx/assets/icon.png` and run `python tools/make_icons.py`.

## Print from any program (system printer)

PrintX runs a small IPP printer on `http://127.0.0.1:631/ipp/print` (only this computer can reach it).
In *Settings > System printer* press **Add to this computer**. If that does not work, add it by hand:

* **Windows:** Settings > Printers & scanners > Add device > Add manually >
  *Select a shared printer by name* > `http://127.0.0.1:631/ipp/print` (uses the built-in IPP Class Driver).
* **macOS / Linux:** add an IPP printer with the address `ipp://127.0.0.1:631/ipp/print`
  (Linux: `lpadmin -p Sayrin_PrintX -E -v ipp://127.0.0.1:631/ipp/print -m everywhere`).

Choose a 12 x 40 mm (or other label) paper size in the program you print from. Pages arrive in PrintX and
either open in the editor or print straight away (*Incoming pages* setting).

## Open PrintX from another program

```bash
printx --open label.json         # starts PrintX, or shows the label in the window that is already open
```

`label.json` is either a saved PrintX label (`{"label": {...}, "rows": [{"kod": "ABC-001"}], "auto_print": true}`)
or ready-made pictures (`{"images": ["<base64 PNG>", ...], "dpi": 300}`). Element fields are listed in
`printx/core/model.py`; all sizes are in millimetres.

## Develop

```bash
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen python -m pytest
```

Layout: `printx/core` (model + renderer, no GUI), `printx/drivers` (printer drivers),
`printx/service.py` (async printer service, no GUI), `printx/ui` (PySide6 interface).

## Türkçe özet

PrintX, masaüstü sürücüsü olmayan Bluetooth etiket yazıcıları için açık kaynak etiket editörü ve yazıcı
yöneticisidir. Etiketi tasarla, pil durumunu canlı gör, tek etiket ya da tablodan toplu bas. Yeni yazıcı
eklemek için `docs/DRIVERS.md` dosyasına bak. Başka bir program (ör. Nexus) `printx --open dosya.json`
komutuyla etiketi PrintX'e açtırabilir.

## License

Apache-2.0 - see [LICENSE](LICENSE) and [NOTICE](NOTICE). You may use, change and share PrintX freely,
also commercially, **as long as you keep the NOTICE (credit to Sayrin Labs)**. The license does not cover the
"Sayrin" name or logo; forks must use another name.

Made by **Sayrin Labs** - [sayrin.com](https://sayrin.com) - info@sayrin.com

Built quickly as an in-house labelling tool, developed with the help of Claude (Anthropic).
Kendi etiketleme ihtiyacımız için hızlıca geliştirildi; geliştirmede Claude (Anthropic) yardımı alındı.
