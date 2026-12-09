# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Niimbot Bluetooth LE driver (D11-H verified on hardware; other models are experimental).

Protocol (reverse engineered by the community, see NiimBlue): packets are
    55 55 <cmd> <len> <data...> <xor checksum> AA AA
and the "connect" packet is prefixed with an extra 0x03 byte.
"""
from __future__ import annotations

import asyncio
import os
import struct
import sys
from typing import Callable, NamedTuple

from PIL import Image

from .base import (PrinterCaps, PrinterDriver, PrinterError, PrinterInfo, PrinterStatus, PrintOptions)

SERVICE_UUID = "e7810a71-73ae-499d-8c15-faa9aef0c3f2"
CHAR_UUID = "bef8d6c9-9c21-4c9e-b632-bd58c1009f9f"

# BLE name prefix -> (dpi, head pixels, label width mm, experimental)
MODELS = {
    "D11_H": (300, 142, 12.0, False),
    "D110": (203, 96, 12.0, True),
    "D11": (203, 96, 12.0, True),
}

CMD_CONNECT, CMD_INFO, CMD_DENSITY, CMD_LABEL_TYPE = 0xC1, 0x40, 0x21, 0x23
CMD_PRINT_START, CMD_PAGE_SIZE, CMD_PRINT_STATUS = 0x01, 0x13, 0xA3
CMD_ROW_EMPTY, CMD_ROW_INDEXED, CMD_ROW_BITMAP = 0x84, 0x83, 0x85
CMD_PAGE_END, CMD_PRINT_END = 0xE3, 0xF3
RESP_PRINT_STATUS, RESP_ERROR, RESP_BATTERY = 0xB3, 0xDB, 0x4A
INFO_BATTERY = 0x0A


def paced_rows() -> bool:
    """Send bitmap rows as acknowledged writes (slower, but nothing is lost).
    macOS keeps a short Bluetooth connection interval and pushes unacknowledged writes faster than the
    printer can take them, so rows get dropped and the label comes out cut off. Windows and Linux are fine
    with fast writes. Override with the environment variable PRINTX_BLE_PACED=1 / 0."""
    env = os.environ.get("PRINTX_BLE_PACED")
    if env in ("0", "1"):
        return env == "1"
    return sys.platform == "darwin"


def model_for(name: str):
    n = (name or "").upper()
    for prefix in sorted(MODELS, key=len, reverse=True):
        if n.startswith(prefix):
            return prefix, MODELS[prefix]
    return None, None


def packet(cmd: int, data: bytes = b"") -> bytes:
    chk = cmd ^ len(data)
    for b in data:
        chk ^= b
    return bytes([0x55, 0x55, cmd, len(data)]) + data + bytes([chk, 0xAA, 0xAA])


class FrameParser:
    """Re-assembles notifications (which may be fragmented or concatenated) into frames."""

    def __init__(self):
        self.buf = bytearray()

    def feed(self, chunk: bytes) -> list:
        self.buf += chunk
        out = []
        while True:
            i = self.buf.find(b"\x55\x55")
            if i < 0:
                self.buf.clear()
                break
            if i:
                del self.buf[:i]
            if len(self.buf) < 7:
                break
            n = self.buf[3]
            if len(self.buf) < 7 + n:
                break
            frame = bytes(self.buf[:7 + n])
            del self.buf[:7 + n]
            chk = frame[2] ^ frame[3]
            for b in frame[4:4 + n]:
                chk ^= b
            if chk == frame[4 + n] and frame[-2:] == b"\xaa\xaa":
                out.append((frame[2], frame[4:4 + n]))
        return out


class Step(NamedTuple):
    data: bytes
    delay: float
    response: bool


def to_head_rows(img: Image.Image, caps: PrinterCaps, flip_done: bool = True) -> Image.Image:
    """Visual label -> 1-bit image whose width is the print head (1 = ink)."""
    img = img.convert("L")
    landscape = img.width >= img.height
    head_side = img.height if landscape else img.width
    length = img.width if landscape else img.height
    if head_side > caps.head_px + 2:
        raise PrinterError(f"Label too wide for this printer: {head_side} px, print head is {caps.head_px} px "
                           f"({caps.width_mm:g} mm). Use a label no taller/wider than {caps.width_mm:g} mm.")
    if not 8 <= length <= caps.max_length_px:
        raise PrinterError(f"Label length not supported ({length} px).")
    if landscape:
        img = img.rotate(90, expand=True)            # feed direction = vertical
    if img.width != caps.head_px:                    # centre narrower labels on the head
        canvas = Image.new("L", (caps.head_px, img.height), 255)
        canvas.paste(img.crop((0, 0, min(img.width, caps.head_px), img.height)),
                     (max(0, (caps.head_px - img.width) // 2), 0))
        img = canvas
    return img.point(lambda p: 255 if p < 128 else 0).convert("1")


def page_steps(bits: Image.Image, density: int) -> list:
    """All packets needed to print one label (before the status polling that follows)."""
    w, h = bits.size
    row_bytes = (w + 7) // 8
    raw = bits.tobytes()
    steps = [
        Step(packet(CMD_DENSITY, bytes([density])), 0.15, True),
        Step(packet(CMD_LABEL_TYPE, bytes([1])), 0.15, True),
        Step(packet(CMD_PRINT_START, struct.pack(">H4xBBB", 1, 0, 0, 0)), 0.15, True),
        Step(packet(CMD_PAGE_SIZE, struct.pack(">HHHHBBBH", h, w, 1, 0, 0, 0, 0, 0)), 0.15, True),
        Step(packet(CMD_PRINT_STATUS, b"\x01"), 0.1, False),
    ]
    for y in range(h):
        row = raw[y * row_bytes:(y + 1) * row_bytes]
        total = sum(bin(b).count("1") for b in row)
        counts = (0, total & 0xFF, (total >> 8) & 0xFF)       # the printer needs the real black count
        if total == 0:
            steps.append(Step(packet(CMD_ROW_EMPTY, struct.pack(">HB", y, 1)), 0.01, False))
        elif total <= 6:
            xs = [x for x in range(row_bytes * 8) if row[x // 8] & (0x80 >> (x % 8))]
            data = struct.pack(">H3BB", y, *counts, 1) + b"".join(struct.pack(">H", x) for x in xs)
            steps.append(Step(packet(CMD_ROW_INDEXED, data), 0.01, False))
        else:
            steps.append(Step(packet(CMD_ROW_BITMAP, struct.pack(">H3BB", y, *counts, 1) + row), 0.01, False))
    steps.append(Step(packet(CMD_PAGE_END, b"\x01"), 0.3, True))
    return steps


class NiimbotDriver(PrinterDriver):
    id = "niimbot"
    title = "Niimbot (Bluetooth)"

    def __init__(self):
        self._client = None
        self._info: PrinterInfo | None = None
        self._parser = FrameParser()
        self._waiters: dict = {}
        self._job = {"page": 0, "feed": 0, "error": None}
        self._lock = None
        self._battery = None
        self._on_disconnect = None

    # -------------------------------------------------------------- discovery
    async def scan(self, timeout: float = 6.0) -> list:
        from bleak import BleakScanner
        found = await BleakScanner.discover(timeout=timeout, return_adv=True)
        out = []
        for dev, adv in found.values():
            name = dev.name or adv.local_name or ""
            prefix, _ = model_for(name)
            if prefix or SERVICE_UUID in [u.lower() for u in (adv.service_uuids or [])]:
                out.append(PrinterInfo(self.id, dev.address, name or "Niimbot", model=prefix or "", rssi=adv.rssi))
        return sorted(out, key=lambda p: -(p.rssi or -999))

    def caps(self, info: PrinterInfo) -> PrinterCaps:
        _, m = model_for(info.name)
        if not m:
            m = (203, 96, 12.0, True)
        return PrinterCaps(dpi=m[0], head_px=m[1], width_mm=m[2], densities=(1, 5), experimental=m[3])

    # -------------------------------------------------------------- connection
    def _rx(self, _, data: bytearray):
        for cmd, payload in self._parser.feed(bytes(data)):
            if cmd == RESP_PRINT_STATUS and len(payload) >= 8:
                self._job["page"], self._job["feed"] = payload[6], payload[7]
            elif cmd == RESP_ERROR and payload:
                self._job["error"] = payload[0]
            w = self._waiters.pop(cmd, None)
            if w and not w.done():
                w.set_result(payload)

    async def _write(self, data: bytes, response: bool = True):
        if self._client is None or not self._client.is_connected:
            raise PrinterError("Printer is not connected.")
        await self._client.write_gatt_char(CHAR_UUID, data, response=response)

    async def _request(self, cmd: int, data: bytes, resp_cmd: int, timeout: float = 2.5) -> bytes:
        fut = asyncio.get_running_loop().create_future()
        self._waiters[resp_cmd] = fut
        await self._write(packet(cmd, data))
        try:
            return await asyncio.wait_for(fut, timeout)
        finally:
            self._waiters.pop(resp_cmd, None)

    async def connect(self, info: PrinterInfo, on_disconnect: Callable[[], None] | None = None) -> PrinterStatus:
        from bleak import BleakClient, BleakScanner
        self._lock = self._lock or asyncio.Lock()
        await self.disconnect()
        dev = await BleakScanner.find_device_by_address(info.id, timeout=10)
        if dev is None:
            raise PrinterError("Printer not found. Is it switched on and not connected to a phone?")
        self._on_disconnect = on_disconnect
        self._parser = FrameParser()

        def lost(_client):
            self._client = None
            if self._on_disconnect:
                self._on_disconnect()

        client = BleakClient(dev, disconnected_callback=lost, timeout=15)
        await client.connect()
        self._client, self._info = client, info
        await client.start_notify(CHAR_UUID, self._rx)
        await self._write(b"\x03" + packet(CMD_CONNECT, b"\x01"))
        await asyncio.sleep(0.3)
        return await self.status()

    async def disconnect(self) -> None:
        c, self._client = self._client, None
        if c is not None:
            try:
                await c.disconnect()
            except Exception:
                pass

    async def status(self) -> PrinterStatus:
        self._lock = self._lock or asyncio.Lock()
        if self._client is None or not self._client.is_connected:
            return PrinterStatus(connected=False, message="Not connected")
        async with self._lock:
            try:
                data = await self._request(CMD_INFO, bytes([INFO_BATTERY]), RESP_BATTERY)
                level = data[0] if data else None
                if level is not None:
                    self._battery = level
            except asyncio.TimeoutError:
                pass
        lvl = self._battery
        return PrinterStatus(connected=True, battery=None if lvl is None else min(100, lvl * 25),
                             battery_steps=None if lvl is None else (lvl, 4))

    # -------------------------------------------------------------- printing
    def prepare(self, img: Image.Image, caps: PrinterCaps, opts: PrintOptions) -> Image.Image:
        if opts.flip:
            img = img.rotate(180)
        return to_head_rows(img, caps)

    async def print(self, images: list, opts: PrintOptions, progress=None) -> None:
        self._lock = self._lock or asyncio.Lock()
        density = max(1, min(5, opts.density))
        paced = paced_rows() if opts.extra.get("paced") is None else bool(opts.extra["paced"])
        async with self._lock:
            for n, bits in enumerate(images, 1):
                self._job.update(page=0, feed=0, error=None)
                for st in page_steps(bits, density):
                    if paced and not st.response:
                        await self._write(st.data, True)         # waits for the printer's acknowledgement
                    else:
                        await self._write(st.data, st.response)
                        await asyncio.sleep(st.delay)
                for _ in range(40):                                       # wait until the label is out
                    await self._write(packet(CMD_PRINT_STATUS, b"\x01"))
                    await asyncio.sleep(0.4)
                    if self._job["error"] is not None:
                        raise PrinterError(f"Printer reported error code 0x{self._job['error']:02x} "
                                           "(cover open? out of labels?)")
                    if self._job["page"] >= 100 and self._job["feed"] >= 100:
                        break
                await self._write(packet(CMD_PRINT_END, b"\x01"))
                await asyncio.sleep(0.5)
                if progress:
                    progress(n, len(images))


DRIVERS = [NiimbotDriver]
