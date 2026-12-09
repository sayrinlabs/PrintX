# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""System printer: a small IPP ("driverless") printer on 127.0.0.1, so any program on the computer
(Word, a PDF reader, Excel, a browser...) can print to PrintX.

Windows adds it with its built-in "Microsoft IPP Class Driver"; macOS and Linux (CUPS) can add it as an
IPP Everywhere printer. Jobs arrive as PWG raster pages and are handed to ``on_job(images, copies, name)``.
Only connections from this computer are accepted.
"""
from __future__ import annotations

import socket
import struct
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

from PIL import Image

PATH = "/ipp/print"
DEFAULT_PORT = 631
FALLBACK_PORT = 8631
MAX_BODY = 64_000_000
MAX_PAGE_PIXELS = 40_000_000

# value tags
INT, BOOL, ENUM = 0x21, 0x22, 0x23
OCTETS, DATE, RES, RANGE, COLL = 0x30, 0x31, 0x32, 0x33, 0x34
TEXT, NAME, KEYWORD, URI, CHARSET, LANG, MIME = 0x41, 0x42, 0x44, 0x45, 0x47, 0x48, 0x49
# status codes
OK, BAD_REQUEST, NOT_FOUND, FORMAT_NOT_SUPPORTED = 0x0000, 0x0400, 0x0406, 0x040A
INTERNAL_ERROR, OP_NOT_SUPPORTED = 0x0500, 0x0501
# operations
OP_PRINT_JOB, OP_VALIDATE_JOB, OP_CANCEL_JOB, OP_GET_JOB, OP_GET_JOBS, OP_GET_PRINTER = 2, 4, 8, 9, 10, 11
OPERATIONS = [OP_PRINT_JOB, OP_VALIDATE_JOB, OP_CANCEL_JOB, OP_GET_JOB, OP_GET_JOBS, OP_GET_PRINTER]

# Label sizes (width x height, mm). Every size is offered in BOTH orientations, so a program that lays out
# a 40 x 12 mm landscape label gets a 40 x 12 page instead of a clipped 12 x 40 one.
LABEL_SIZES_MM = [(40, 12), (30, 12), (50, 12), (25, 12), (20, 12), (30, 15), (40, 30), (50, 30), (50, 80), (70, 50)]
MEDIA = []                                   # (x, y) in 1/100 mm
for _w, _h in LABEL_SIZES_MM:
    for _m in ((_w * 100, _h * 100), (_h * 100, _w * 100)):
        if _m not in MEDIA:
            MEDIA.append(_m)
CUSTOM_MIN, CUSTOM_MAX = (500, 500), (12000, 30000)     # free custom size range: 5x5 mm ... 120x300 mm


def media_name(x: int, y: int) -> str:
    return f"custom_{x // 100}x{y // 100}mm_{x // 100}x{y // 100}mm"


# ------------------------------------------------------------------ IPP decoding
def _u16(b, i):
    return int.from_bytes(b[i:i + 2], "big")


def _value(tag, v):
    if tag in (INT, ENUM) and len(v) == 4:
        return struct.unpack(">i", v)[0]
    if tag == BOOL:
        return bool(v[0]) if v else False
    if tag == RES and len(v) == 9:
        return struct.unpack(">iib", v)
    if tag == RANGE and len(v) == 8:
        return struct.unpack(">ii", v)
    if tag == OCTETS:
        return v
    try:
        return v.decode("utf-8")
    except UnicodeDecodeError:
        return v


def _collection(b, i, depth=0):
    if depth > 8:
        raise ValueError("collection too deep")
    d, member = {}, None
    while i < len(b):
        tag = b[i]
        i += 1
        nl = _u16(b, i)
        i += 2 + nl
        vl = _u16(b, i)
        i += 2
        v = b[i:i + vl]
        i += vl
        if tag == 0x37:
            return d, i
        if tag == 0x4A:
            member = v.decode("utf-8", "replace")
            continue
        val, i = (_collection(b, i, depth + 1) if tag == COLL else (_value(tag, v), i))
        if member is not None:
            d.setdefault(member, []).append(val)
    raise ValueError("unterminated collection")


def parse_request(b: bytes):
    """-> (version, operation, request_id, groups, document_offset); groups = [(tag, {name: [values]})]"""
    if len(b) < 9:
        raise ValueError("IPP message too short")
    version, op, rid = (b[0], b[1]), _u16(b, 2), struct.unpack(">I", b[4:8])[0]
    i, groups, cur, name = 8, [], None, None
    while True:
        if i >= len(b):
            raise ValueError("IPP message not terminated")
        tag = b[i]
        i += 1
        if tag == 0x03:
            break
        if tag <= 0x0F:
            cur, name = {}, None
            groups.append((tag, cur))
            continue
        nl = _u16(b, i)
        i += 2
        new = b[i:i + nl].decode("utf-8", "replace")
        i += nl
        vl = _u16(b, i)
        i += 2
        v = b[i:i + vl]
        i += vl
        if new:
            name = new
        if cur is None or name is None:
            raise ValueError("bad attribute order")
        val, i = (_collection(b, i) if tag == COLL else (_value(tag, v), i))
        cur.setdefault(name, []).append(val)
    return version, op, rid, groups, i


def group(groups, tag) -> dict:
    for t, d in groups:
        if t == tag:
            return d
    return {}


# ------------------------------------------------------------------ IPP encoding
def _enc(tag, v) -> bytes:
    if tag in (INT, ENUM):
        return struct.pack(">i", v)
    if tag == BOOL:
        return b"\x01" if v else b"\x00"
    if tag == RES:
        return struct.pack(">iib", *v)
    if tag == RANGE:
        return struct.pack(">ii", *v)
    if tag == DATE:
        t = datetime.now(timezone.utc)
        return struct.pack(">HBBBBBBcBB", t.year, t.month, t.day, t.hour, t.minute, t.second, 0, b"+", 0, 0)
    return v.encode("utf-8") if isinstance(v, str) else v


def _members(d: dict) -> bytes:
    out = b""
    for k, (tag, vals) in d.items():
        kb = k.encode()
        out += b"\x4a\x00\x00" + struct.pack(">H", len(kb)) + kb
        for v in vals:
            if tag == COLL:
                out += b"\x34\x00\x00\x00\x00" + _members(v)
            else:
                vb = _enc(tag, v)
                out += bytes([tag]) + b"\x00\x00" + struct.pack(">H", len(vb)) + vb
    return out + b"\x37\x00\x00\x00\x00"


def attr(tag, name, *values) -> bytes:
    out = b""
    for n, v in enumerate(values):
        nb = (name if n == 0 else "").encode()
        if tag == COLL:
            out += b"\x34" + struct.pack(">H", len(nb)) + nb + b"\x00\x00" + _members(v)
        else:
            vb = _enc(tag, v)
            out += bytes([tag]) + struct.pack(">H", len(nb)) + nb + struct.pack(">H", len(vb)) + vb
    return out


def response(version, rid, status, *groups) -> bytes:
    out = bytes(version) + struct.pack(">HI", status, rid) + b"\x01"
    out += attr(CHARSET, "attributes-charset", "utf-8") + attr(LANG, "attributes-natural-language", "en")
    return out + b"".join(groups) + b"\x03"


# ------------------------------------------------------------------ PWG raster
def decode_pwg(data: bytes) -> list:
    """image/pwg-raster -> list of PIL 'L' images (0 = black)."""
    if data[:4] != b"RaS2":
        raise ValueError("document is not PWG raster")
    i, pages = 4, []
    try:
        while i + 1796 <= len(data):
            h = data[i:i + 1796]
            i += 1796
            w, hh = struct.unpack(">II", h[372:380])
            bpp, bpl = struct.unpack(">II", h[388:396])
            cs = struct.unpack(">I", h[400:404])[0]
            if not (0 < w <= 12000 and 0 < hh <= 24000 and 0 < bpl <= 12000 * 4) or w * hh > MAX_PAGE_PIXELS:
                raise ValueError(f"bad raster header ({w}x{hh})")
            if bpp not in (1, 8, 24):
                raise ValueError(f"unsupported bit depth {bpp}")
            unit = max(1, (bpp + 7) // 8)
            body = bytearray()
            y = 0
            while y < hh:
                rep = data[i] + 1
                i += 1
                line = bytearray()
                while len(line) < bpl:
                    c = data[i]
                    i += 1
                    if c < 128:
                        line += data[i:i + unit] * (c + 1)
                        i += unit
                    else:
                        n = 257 - c
                        line += data[i:i + n * unit]
                        i += n * unit
                if len(line) != bpl:
                    raise ValueError("corrupt raster line")
                rep = min(rep, hh - y)
                body += bytes(line) * rep
                y += rep
            body = bytes(body)
            if bpp == 1:
                im = Image.frombytes("1", (w, hh), body, "raw", "1", bpl, 1).convert("L")
            elif bpp == 8:
                im = Image.frombytes("L", (w, hh), body, "raw", "L", bpl, 1)
            else:
                im = Image.frombytes("RGB", (w, hh), body, "raw", "RGB", bpl, 1).convert("L")
            if cs == 3:                                   # K colour space: 1 / 255 = black
                im = im.point(lambda p: 255 - p)
            pages.append(im)
    except IndexError:
        raise ValueError("raster data is incomplete") from None
    if not pages:
        raise ValueError("document has no pages")
    return pages


# ------------------------------------------------------------------ printer
class SystemPrinter:
    """IPP printer on 127.0.0.1. on_job(images, copies, job_name) is called from a server thread."""

    def __init__(self, on_job: Callable, name: str = "Sayrin PrintX", port: int = DEFAULT_PORT,
                 info: str = "Sayrin PrintX label printer"):
        self.on_job = on_job
        self.name = name
        self.info = info
        self.want_port = port
        self.port = None
        self.server = None
        self.uuid = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_DNS, "sayrin-printx-" + name))
        self.started = time.time()
        self.jobs: dict = {}
        self._next = 1
        self._lock = threading.Lock()
        self.last_error = ""

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}{PATH}" if self.port else ""

    def start(self) -> bool:
        ports = [self.want_port] + ([FALLBACK_PORT] if self.want_port == DEFAULT_PORT else [])
        for p in ports:
            try:
                srv = ThreadingHTTPServer(("127.0.0.1", p), _make_handler(self))
            except OSError as e:
                self.last_error = str(e)
                continue
            srv.daemon_threads = True
            self.server, self.port = srv, srv.server_address[1]
            threading.Thread(target=srv.serve_forever, daemon=True, name="printx-ipp").start()
            return True
        return False

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server, self.port = None, None

    # -------------------------------------------------------------- attributes
    def _media_col(self, x, y):
        return {"media-size": (COLL, [{"x-dimension": (INT, [x]), "y-dimension": (INT, [y])}]),
                "media-bottom-margin": (INT, [0]), "media-left-margin": (INT, [0]),
                "media-right-margin": (INT, [0]), "media-top-margin": (INT, [0]),
                "media-source": (KEYWORD, ["main"]), "media-type": (KEYWORD, ["labels"])}

    def printer_attributes(self, host: str) -> list:
        uri, res, a = f"ipp://{host}{PATH}", (300, 300, 3), []

        def add(tag, name, *v):
            a.append((name, attr(tag, name, *v)))
        add(URI, "printer-uri-supported", uri)
        add(KEYWORD, "uri-security-supported", "none")
        add(KEYWORD, "uri-authentication-supported", "none")
        add(NAME, "printer-name", self.name)
        add(TEXT, "printer-info", self.info)
        add(TEXT, "printer-location", "")
        add(TEXT, "printer-make-and-model", "Sayrin PrintX")
        add(URI, "printer-more-info", "https://sayrin.com")
        add(URI, "printer-uuid", self.uuid)
        add(ENUM, "printer-state", 3)
        add(KEYWORD, "printer-state-reasons", "none")
        add(TEXT, "printer-state-message", "")
        add(BOOL, "printer-is-accepting-jobs", True)
        add(INT, "queued-job-count", 0)
        add(KEYWORD, "ipp-versions-supported", "1.1", "2.0")
        add(ENUM, "operations-supported", *OPERATIONS)
        add(CHARSET, "charset-configured", "utf-8")
        add(CHARSET, "charset-supported", "utf-8")
        add(LANG, "natural-language-configured", "en")
        add(LANG, "generated-natural-language-supported", "en")
        add(MIME, "document-format-default", "image/pwg-raster")
        add(MIME, "document-format-supported", "image/pwg-raster", "application/octet-stream")
        add(KEYWORD, "pdl-override-supported", "not-attempted")
        add(KEYWORD, "compression-supported", "none")
        add(BOOL, "color-supported", False)
        add(INT, "pages-per-minute", 5)
        add(BOOL, "multiple-document-jobs-supported", False)
        add(INT, "printer-up-time", int(time.time() - self.started) + 1)
        add(DATE, "printer-current-time", None)
        add(KEYWORD, "job-creation-attributes-supported", "copies", "media", "media-col", "orientation-requested",
            "print-color-mode", "print-quality", "printer-resolution", "sides")
        add(RANGE, "copies-supported", (1, 100))
        add(INT, "copies-default", 1)
        add(ENUM, "orientation-requested-supported", 3, 4)
        add(ENUM, "orientation-requested-default", 3)
        add(KEYWORD, "sides-supported", "one-sided")
        add(KEYWORD, "sides-default", "one-sided")
        add(KEYWORD, "print-color-mode-supported", "monochrome")
        add(KEYWORD, "print-color-mode-default", "monochrome")
        add(ENUM, "print-quality-supported", 3, 4, 5)
        add(ENUM, "print-quality-default", 4)
        add(RES, "printer-resolution-supported", res)
        add(RES, "printer-resolution-default", res)
        add(ENUM, "finishings-supported", 3)
        add(ENUM, "finishings-default", 3)
        add(BOOL, "page-ranges-supported", False)
        add(KEYWORD, "pwg-raster-document-type-supported", "black_1", "sgray_8")
        add(RES, "pwg-raster-document-resolution-supported", res)
        add(KEYWORD, "pwg-raster-document-sheet-back", "normal")
        add(KEYWORD, "media-supported", *[media_name(x, y) for x, y in MEDIA],
            f"custom_min_{CUSTOM_MIN[0] // 100}x{CUSTOM_MIN[1] // 100}mm",
            f"custom_max_{CUSTOM_MAX[0] // 100}x{CUSTOM_MAX[1] // 100}mm")
        add(KEYWORD, "media-default", media_name(*MEDIA[0]))
        add(KEYWORD, "media-ready", media_name(*MEDIA[0]))
        add(KEYWORD, "media-type-supported", "labels")
        add(KEYWORD, "media-source-supported", "main")
        for side in ("bottom", "left", "right", "top"):
            add(INT, f"media-{side}-margin-supported", 0)
        add(COLL, "media-size-supported", *[{"x-dimension": (INT, [x]), "y-dimension": (INT, [y])} for x, y in MEDIA],
            {"x-dimension": (RANGE, [(CUSTOM_MIN[0], CUSTOM_MAX[0])]),
             "y-dimension": (RANGE, [(CUSTOM_MIN[1], CUSTOM_MAX[1])])})
        add(COLL, "media-col-default", self._media_col(*MEDIA[0]))
        add(COLL, "media-col-ready", self._media_col(*MEDIA[0]))
        add(COLL, "media-col-database", *[self._media_col(x, y) for x, y in MEDIA])
        add(KEYWORD, "media-col-supported", "media-size", "media-bottom-margin", "media-left-margin",
            "media-right-margin", "media-top-margin", "media-source", "media-type")
        return a

    def _job_attrs(self, job, host) -> bytes:
        reasons = {3: "none", 5: "job-printing", 7: "job-canceled-by-user", 8: "aborted-by-system",
                   9: "job-completed-successfully"}
        return (attr(INT, "job-id", job["id"]) + attr(URI, "job-uri", f"ipp://{host}{PATH}/{job['id']}") +
                attr(URI, "job-printer-uri", f"ipp://{host}{PATH}") + attr(NAME, "job-name", job["name"]) +
                attr(NAME, "job-originating-user-name", job["user"]) + attr(ENUM, "job-state", job["state"]) +
                attr(KEYWORD, "job-state-reasons", reasons.get(job["state"], "none")) +
                attr(INT, "time-at-creation", job["created"]) +
                attr(INT, "job-impressions-completed", job["pages"] if job["state"] == 9 else 0))

    # -------------------------------------------------------------- requests
    def handle(self, body: bytes, host: str) -> bytes:
        try:
            version, op, rid, groups, doc_at = parse_request(body)
        except Exception:
            return response((1, 1), 0, BAD_REQUEST)
        ops, job_group = group(groups, 0x01), group(groups, 0x02)
        if op == OP_GET_PRINTER:
            want = set(ops.get("requested-attributes", []))
            items = self.printer_attributes(host)
            if want and not want & {"all", "printer-description", "job-template"}:
                items = [i for i in items if i[0] in want]
            return response(version, rid, OK, b"\x04" + b"".join(b for _, b in items))
        if op == OP_VALIDATE_JOB:
            return response(version, rid, OK)
        if op == OP_PRINT_JOB:
            try:
                pages = decode_pwg(body[doc_at:])
            except Exception as e:
                self.last_error = str(e)
                return response(version, rid, FORMAT_NOT_SUPPORTED, b"\x01" + attr(TEXT, "status-message", str(e)))
            try:
                copies = max(1, min(int((job_group.get("copies") or [1])[0]), 100))
            except (TypeError, ValueError):
                copies = 1
            with self._lock:
                job = {"id": self._next, "name": str((ops.get("job-name") or ["document"])[0])[:200],
                       "user": str((ops.get("requesting-user-name") or ["user"])[0])[:100], "state": 9,
                       "created": int(time.time() - self.started), "pages": len(pages)}
                self._next += 1
                self.jobs[job["id"]] = job
                while len(self.jobs) > 50:
                    self.jobs.pop(next(iter(self.jobs)))
            try:
                self.on_job(pages, copies, job["name"])
            except Exception as e:
                job["state"] = 8
                self.last_error = str(e)
            return response(version, rid, OK, b"\x02" + self._job_attrs(job, host))
        if op in (OP_GET_JOB, OP_CANCEL_JOB):
            jid = (ops.get("job-id") or [None])[0]
            if jid is None:
                tail = str((ops.get("job-uri") or [""])[0]).rsplit("/", 1)[-1]
                jid = int(tail) if tail.isdigit() else None
            job = self.jobs.get(jid)
            if not job:
                return response(version, rid, NOT_FOUND)
            if op == OP_CANCEL_JOB:
                return response(version, rid, OK)
            return response(version, rid, OK, b"\x02" + self._job_attrs(job, host))
        if op == OP_GET_JOBS:
            done = (ops.get("which-jobs") or ["not-completed"])[0] == "completed"
            out = b"".join(b"\x02" + self._job_attrs(j, host) for j in self.jobs.values()
                           if (j["state"] in (7, 8, 9)) == done)
            return response(version, rid, OK, out)
        return response(version, rid, OP_NOT_SUPPORTED)


def _make_handler(printer: SystemPrinter):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _local(self) -> bool:
            return self.client_address[0] in ("127.0.0.1", "::1")

        def _body(self) -> bytes:
            if "chunked" in self.headers.get("Transfer-Encoding", "").lower():
                out = bytearray()
                while True:
                    n = int((self.rfile.readline(64).strip().split(b";")[0] or b"0"), 16)
                    if n == 0:
                        while self.rfile.readline(1024).strip():
                            pass
                        return bytes(out)
                    out += self.rfile.read(n)
                    self.rfile.readline(8)
                    if len(out) > MAX_BODY:
                        raise ValueError("request too large")
            n = int(self.headers.get("Content-Length", 0))
            if n > MAX_BODY:
                raise ValueError("request too large")
            return self.rfile.read(n)

        def _send(self, code, data: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            if not self._local():
                self.close_connection = True
                return self._send(403, b"", "text/plain")
            try:
                body = self._body()
            except Exception:
                self.close_connection = True
                return
            host = self.headers.get("Host") or f"127.0.0.1:{printer.port}"
            try:
                out = printer.handle(body, host)
            except Exception:
                out = response((1, 1), 0, INTERNAL_ERROR)
            self._send(200, out, "application/ipp")

        def do_GET(self):
            self._send(200, f"{printer.name} - IPP printer: http://127.0.0.1:{printer.port}{PATH}\n".encode(),
                       "text/plain; charset=utf-8")
    return Handler


def page_looks_clipped(im: Image.Image, edge_px: int = 2) -> bool:
    """True when ink touches the right or bottom edge of the page - a sign that the sending program used a
    different paper size / orientation and part of the label was cut off."""
    g = im.convert("L")
    w, h = g.size
    if w < 8 or h < 8:
        return False
    right = g.crop((w - edge_px, 0, w, h)).getextrema()[0]
    bottom = g.crop((0, h - edge_px, w, h)).getextrema()[0]
    return right < 128 or bottom < 128


# ------------------------------------------------------------------ OS integration
def add_to_system(url: str, name: str = "Sayrin PrintX") -> tuple:
    """Try to add the printer to the operating system. Returns (ok, message)."""
    try:
        if sys.platform.startswith("win"):
            ps = (f"Add-Printer -Name '{name}' -IppURL '{url}' -ErrorAction Stop")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                               timeout=90, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0:
                return True, ""
            r2 = subprocess.run(["rundll32", "printui.dll,PrintUIEntry", "/in", "/n", url], timeout=90)
            return r2.returncode == 0, (r.stderr or "").strip()[:400]
        ipp = url.replace("http://", "ipp://")
        r = subprocess.run(["lpadmin", "-p", name.replace(" ", "_"), "-E", "-v", ipp, "-m", "everywhere"],
                           capture_output=True, text=True, timeout=90)
        return r.returncode == 0, (r.stderr or "").strip()[:400]
    except Exception as e:
        return False, str(e)


def port_free(port: int) -> bool:
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()
