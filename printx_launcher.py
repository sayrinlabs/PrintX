# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Entry point for frozen builds (PyInstaller needs a script without relative imports)."""
import sys

from printx.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
