# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Printer service: owns an asyncio loop thread and exposes plain, thread-safe methods.

GUI-independent on purpose so scripts and tests can use it too. Events are delivered to
``on_event(kind, payload)`` from the loop thread:
    scan_done(list[PrinterInfo]) | connected(PrinterInfo, PrinterStatus) | disconnected(PrinterInfo)
    status(PrinterInfo, PrinterStatus) | progress(done, total) | print_done(None) | error(str)
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import threading
from typing import Callable, Optional

from . import drivers
from .drivers.base import PrinterCaps, PrinterError, PrinterInfo, PrinterStatus, PrintOptions


class PrinterService:
    def __init__(self, on_event: Optional[Callable] = None, poll_interval: float = 15.0):
        self.on_event = on_event or (lambda kind, payload: None)
        self.poll_interval = poll_interval
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self._run, daemon=True, name="printx-io")
        self.thread.start()
        self.drivers: dict = {}               # id -> driver instance (lazy)
        self.current: Optional[PrinterInfo] = None
        self.last_status: Optional[PrinterStatus] = None
        self._poll_task = None
        self._printing = False
        self._connecting = False

    def _run(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def _emit(self, kind, payload=None):
        try:
            self.on_event(kind, payload)
        except Exception:
            pass

    def _submit(self, coro) -> concurrent.futures.Future:
        return asyncio.run_coroutine_threadsafe(coro, self.loop)

    def driver(self, driver_id: str):
        if driver_id not in self.drivers:
            if not drivers.DRIVERS:
                drivers.load_all()
            self.drivers[driver_id] = drivers.DRIVERS[driver_id]()
        return self.drivers[driver_id]

    # ------------------------------------------------------------ scan
    def scan(self, timeout: float = 6.0, driver_ids=None) -> concurrent.futures.Future:
        async def go():
            if not drivers.DRIVERS:
                drivers.load_all()
            found: list = []
            for did in (driver_ids or list(drivers.DRIVERS)):
                try:
                    found += await self.driver(did).scan(timeout)
                except Exception as e:
                    self._emit("error", f"{drivers.DRIVERS[did].title}: {e}")
            self._emit("scan_done", found)
            return found
        return self._submit(go())

    # ------------------------------------------------------------ connection
    def connect(self, info: PrinterInfo) -> concurrent.futures.Future:
        async def go():
            if self._connecting:
                raise PrinterError("Connection already in progress")
            self._connecting = True
            try:
                if self.current and self.current.key != info.key:
                    await self.driver(self.current.driver).disconnect()
                st = await self.driver(info.driver).connect(info, on_disconnect=lambda: self._lost(info))
                self.current, self.last_status = info, st
                self._emit("connected", (info, st))
                if self._poll_task is None or self._poll_task.done():
                    self._poll_task = self.loop.create_task(self._poll())
                return st
            except Exception as e:
                self._emit("error", str(e) or e.__class__.__name__)
                raise
            finally:
                self._connecting = False
        return self._submit(go())

    def _lost(self, info: PrinterInfo):
        if self.current and self.current.key == info.key:
            self.last_status = PrinterStatus(connected=False, message="Connection lost")
            self._emit("disconnected", info)

    def disconnect(self) -> concurrent.futures.Future:
        async def go():
            if self.current:
                info, self.current = self.current, None
                await self.driver(info.driver).disconnect()
                self.last_status = None
                self._emit("disconnected", info)
        return self._submit(go())

    async def _poll(self):
        while self.current is not None:
            await asyncio.sleep(self.poll_interval)
            if self.current is None or self._printing:
                continue
            try:
                await self._refresh()
            except Exception:
                pass

    async def _refresh(self) -> PrinterStatus:
        info = self.current
        st = await self.driver(info.driver).status()
        self.last_status = st
        self._emit("status", (info, st))
        return st

    def refresh_status(self) -> concurrent.futures.Future:
        async def go():
            if not self.current:
                raise PrinterError("No printer connected")
            return await self._refresh()
        return self._submit(go())

    # ------------------------------------------------------------ printing
    def caps(self) -> Optional[PrinterCaps]:
        return self.driver(self.current.driver).caps(self.current) if self.current else None

    def print_images(self, images: list, opts: PrintOptions) -> concurrent.futures.Future:
        """images: visual label images (PIL) at the printer's dpi. Each is printed opts.copies times."""
        async def go():
            if not self.current:
                raise PrinterError("No printer selected. Connect a printer first.")
            drv = self.driver(self.current.driver)
            caps = drv.caps(self.current)
            prepared = []
            for img in images:
                p = drv.prepare(img, caps, opts)
                prepared += [p] * max(1, opts.copies)
            if not 1 <= len(prepared) <= 500:
                raise PrinterError("1-500 labels per job")
            self._printing = True
            try:
                await drv.print(prepared, opts, lambda d, t: self._emit("progress", (d, t)))
                self._emit("print_done", None)
            except Exception as e:
                self._emit("error", str(e) or e.__class__.__name__)
                raise
            finally:
                self._printing = False
        return self._submit(go())

    def shutdown(self):
        try:
            self.disconnect().result(timeout=5)
        except Exception:
            pass

        async def stop():
            if self._poll_task:
                self._poll_task.cancel()
        try:
            self._submit(stop()).result(2)
        except Exception:
            pass
        self.loop.call_soon_threadsafe(self.loop.stop)
