# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Virtual printer: writes every label as a PNG. Useful for testing without hardware."""
from __future__ import annotations

import time
from pathlib import Path

from PIL import Image

from .base import PrinterCaps, PrinterDriver, PrinterInfo, PrinterStatus, PrintOptions


def default_output_dir() -> Path:
    return Path.home() / "PrintX-output"


class VirtualDriver(PrinterDriver):
    id = "virtual"
    title = "Virtual printer (PNG files)"

    def __init__(self, out_dir=None):
        self.out_dir = Path(out_dir) if out_dir else default_output_dir()
        self.count = 0

    async def scan(self, timeout: float = 6.0) -> list:
        return [PrinterInfo(self.id, "png", "Virtual printer (PNG files)", model="virtual")]

    def caps(self, info: PrinterInfo) -> PrinterCaps:
        return PrinterCaps(dpi=300, head_px=10_000, width_mm=400, densities=(1, 5), max_length_px=20_000)

    async def connect(self, info, on_disconnect=None) -> PrinterStatus:
        return await self.status()

    async def status(self) -> PrinterStatus:
        return PrinterStatus(connected=True, battery=100, message=str(self.out_dir))

    async def print(self, images: list, opts: PrintOptions, progress=None) -> None:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        for i, img in enumerate(images, 1):
            self.count += 1
            img.convert("L").save(self.out_dir / f"label-{stamp}-{self.count:04d}.png", dpi=(300, 300))
            if progress:
                progress(i, len(images))


DRIVERS = [VirtualDriver]
