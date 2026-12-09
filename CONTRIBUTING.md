# Contributing

Thanks for helping! Most welcome right now:

* **Printer drivers** - see [docs/DRIVERS.md](docs/DRIVERS.md). Please say which model you tested on real
  hardware; untested models must set `PrinterCaps(experimental=True)`.
* **Translations** - add a dictionary to `printx/i18n.py`.
* Bug reports with the printer model, operating system and the console output.

Before a pull request:

```bash
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen python -m pytest
```

Keep `printx/core` and `printx/service.py` free of GUI code so they stay testable.
By contributing you agree that your contribution is released under the Apache-2.0 license.
