# Security

Report security problems privately to **info@sayrin.com** (please do not open a public issue first).

## What is safe

* **Label files (`.printx`, `.json`) are plain data.** PrintX never runs code from them. Damaged or hostile
  files are limited (file size, number of elements, text length, data rows, image size) and refused with a
  message instead of freezing or crashing the app.
* **Driver files are code.** Files in `~/.printx/drivers/` are Python and run with your permissions, so
  PrintX only loads them after you enable *Settings > Drivers > Load drivers from the drivers folder*.
  Only use driver files you trust. Drivers installed with `pip` are loaded like any installed package.
* **Other programs** can only hand PrintX a file to open (same rules as above); PrintX never prints
  automatically unless the file asks for `auto_print`, and even then the print dialog is shown first.

* **System printer** listens only on 127.0.0.1 and refuses other computers. It accepts PWG raster pages
  only (no scripts or documents are executed) and can be turned off in Settings.

## Downloading PrintX

Only download builds from the official GitHub releases. Each release lists SHA256 checksums
(`SHA256SUMS.txt`). Check a download on Windows with:

```
certutil -hashfile PrintX-Setup-0.0.6.exe SHA256
```
