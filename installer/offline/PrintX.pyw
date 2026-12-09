# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Starts Sayrin PrintX from the offline package: the bundled Python runs the open source code in app/."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "app"))

from printx.__main__ import main  # noqa: E402

sys.exit(main())
