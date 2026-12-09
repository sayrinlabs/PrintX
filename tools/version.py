# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Print the PrintX version (single source of truth: printx/__init__.py)."""
import re
from pathlib import Path

text = (Path(__file__).resolve().parent.parent / "printx" / "__init__.py").read_text(encoding="utf-8")
print(re.search(r'__version__\s*=\s*"([^"]+)"', text).group(1))
