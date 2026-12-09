# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Driver interface. To add a printer brand, subclass PrinterDriver (see docs/DRIVERS.md)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from PIL import Image


@dataclass
class PrinterCaps:
    dpi: int = 300
    head_px: int = 142                # print head width in pixels
    width_mm: float = 12.0            # maximum label width (print head side)
    densities: tuple = (1, 5)         # (min, max) darkness
    max_length_px: int = 2400
    experimental: bool = False        # True when the model is not verified on real hardware


@dataclass
class PrinterInfo:
    driver: str                       # driver id, e.g. "niimbot"
    id: str                           # unique within the driver (BLE address, device path, ...)
    name: str
    model: str = ""
    rssi: Optional[int] = None
    extra: dict = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.driver}:{self.id}"


@dataclass
class PrinterStatus:
    connected: bool = False
    battery: Optional[int] = None     # percent, None = unknown
    battery_steps: Optional[tuple] = None   # (level, max) when the printer only reports coarse steps
    charging: Optional[bool] = None
    message: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class PrintOptions:
    density: int = 3
    copies: int = 1
    flip: bool = False                # rotate the label 180 degrees
    extra: dict = field(default_factory=dict)


Progress = Callable[[int, int], None]     # (labels_done, labels_total)


class PrinterError(RuntimeError):
    """Raised by drivers for errors that should be shown to the user as-is."""


class PrinterDriver:
    """One instance per application. Methods are coroutines and run on the service's event loop."""

    id = "base"
    title = "Base driver"

    async def scan(self, timeout: float = 6.0) -> list:
        """Return a list of PrinterInfo found nearby / installed."""
        raise NotImplementedError

    def caps(self, info: PrinterInfo) -> PrinterCaps:
        return PrinterCaps()

    async def connect(self, info: PrinterInfo, on_disconnect: Callable[[], None] | None = None) -> PrinterStatus:
        raise NotImplementedError

    async def disconnect(self) -> None:
        pass

    async def status(self) -> PrinterStatus:
        raise NotImplementedError

    def prepare(self, img: Image.Image, caps: PrinterCaps, opts: PrintOptions) -> Image.Image:
        """Turn the visual label image (as the user sees it) into what print() expects."""
        return img.rotate(180) if opts.flip else img

    async def print(self, images: list, opts: PrintOptions, progress: Progress | None = None) -> None:
        raise NotImplementedError
