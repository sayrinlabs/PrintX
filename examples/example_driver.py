# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Minimal PrintX driver example. Copy this file to  ~/.printx/drivers/  and restart PrintX:
a new printer called "Console printer" appears in the Printers panel.

A driver needs: scan() -> printers, connect(), status(), caps() and print().
Images arrive already prepared by prepare() (default: optional 180 degree flip, nothing else).
"""
from printx.drivers.base import PrinterCaps, PrinterDriver, PrinterInfo, PrinterStatus, PrintOptions


class ConsoleDriver(PrinterDriver):
    id = "console"                      # unique id
    title = "Console printer (example)"

    async def scan(self, timeout=6.0):
        return [PrinterInfo(driver=self.id, id="console-1", name="Console printer", model="demo")]

    def caps(self, info):
        # dpi, print-head width in pixels, label width in mm
        return PrinterCaps(dpi=203, head_px=384, width_mm=48)

    async def connect(self, info, on_disconnect=None):
        return await self.status()

    async def status(self):
        # battery is a percentage or None when the printer cannot report it
        return PrinterStatus(connected=True, battery=87, message="ready")

    async def print(self, images, opts: PrintOptions, progress=None):
        for n, img in enumerate(images, 1):
            print(f"[console printer] label {n}/{len(images)}: {img.width}x{img.height}px, darkness {opts.density}")
            if progress:
                progress(n, len(images))


DRIVERS = [ConsoleDriver]          # PrintX looks for this list
