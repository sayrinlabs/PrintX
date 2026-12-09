# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
import http.client
import socket
import struct
import time

import numpy as np
import pytest
from PIL import Image, ImageDraw

from printx import sysprinter as SP


# ---------------------------------------------------------------- helpers: a tiny PWG raster writer
def pwg(pages, bpp=1, cs=3):
    out = b"RaS2"
    for im in pages:
        w, h = im.size
        a = np.array(im.convert("L"))
        if bpp == 1:
            bits = (a < 128) if cs == 3 else ~(a < 128)
            bpl = (w + 7) // 8
            rows = [np.packbits(r.astype(np.uint8)).tobytes() for r in bits]
        else:
            bpl, rows = w, [r.tobytes() for r in a]
        hd = bytearray(1796)
        hd[0:9] = b"PwgRaster"
        struct.pack_into(">II", hd, 276, 300, 300)
        struct.pack_into(">II", hd, 372, w, h)
        struct.pack_into(">III", hd, 384, 1 if bpp == 1 else 8, bpp, bpl)
        struct.pack_into(">I", hd, 400, cs)
        out += bytes(hd)
        i = 0
        while i < h:
            n = 1
            while i + n < h and n < 256 and rows[i + n] == rows[i]:
                n += 1
            out += bytes([n - 1])
            r, j = rows[i], 0
            while j < len(r):
                k = 1
                while j + k < len(r) and k < 128 and r[j + k] == r[j]:
                    k += 1
                if k >= 2:
                    out += bytes([k - 1, r[j]]); j += k
                else:
                    l = 1
                    while j + l < len(r) and l < 128 and not (j + l + 1 < len(r) and r[j + l] == r[j + l + 1]):
                        l += 1
                    out += (bytes([0, r[j]]) if l == 1 else bytes([257 - l]) + r[j:j + l]); j += l
            i += n
    return out


def request(op, attrs=b"", doc=b"", rid=7):
    b = struct.pack(">BBHI", 2, 0, op, rid) + b"\x01"
    b += SP.attr(SP.CHARSET, "attributes-charset", "utf-8") + SP.attr(SP.LANG, "attributes-natural-language", "en")
    b += SP.attr(SP.URI, "printer-uri", "ipp://127.0.0.1/ipp/print") + attrs
    return b + b"\x03" + doc


def sample(w=142, h=472):
    im = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(im)
    d.rectangle((10, 20, 60, 200), fill=0)
    d.text((70, 300), "Hi", fill=0)
    return im


@pytest.fixture
def printer():
    got = []
    p = SP.SystemPrinter(lambda pages, copies, name: got.append((pages, copies, name)), port=0)
    assert p.start()
    p.got = got
    yield p
    p.stop()


def post(p, body, chunked=False, expect=False):
    c = http.client.HTTPConnection("127.0.0.1", p.port, timeout=10)
    h = {"Content-Type": "application/ipp"}
    if expect:
        h["Expect"] = "100-continue"
    if chunked:
        c.request("POST", SP.PATH, body=(body[i:i + 900] for i in range(0, len(body), 900)), headers=h,
                  encode_chunked=True)
    else:
        c.request("POST", SP.PATH, body=body, headers=h)
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, data


def status(data):
    return struct.unpack(">H", data[2:4])[0]


# ---------------------------------------------------------------- tests
@pytest.mark.parametrize("bpp,cs", [(1, 3), (1, 18), (8, 18)])
def test_decode_pwg_roundtrip(bpp, cs):
    im = sample()
    out = SP.decode_pwg(pwg([im, im.rotate(180)], bpp, cs))
    assert len(out) == 2 and out[0].size == (142, 472)
    ref = np.array(im) < 128
    assert np.array_equal(np.array(out[0]) < 128, ref)


def test_decode_rejects_garbage():
    for bad in (b"%PDF-1.7", b"RaS2" + b"\0" * 10, b"RaS2" + bytes(1796)):
        with pytest.raises(ValueError):
            SP.decode_pwg(bad)


def test_printer_attributes(printer):
    st, d = post(printer, request(SP.OP_GET_PRINTER))
    assert st == 200 and status(d) == SP.OK
    _v, _op, _rid, groups, _i = SP.parse_request(d)        # same TLV format as requests
    attrs = SP.group(groups, 0x04)
    assert attrs["printer-name"] == ["Sayrin PrintX"]
    assert "image/pwg-raster" in attrs["document-format-supported"]
    assert attrs["media-default"] == ["custom_40x12mm_40x12mm"]
    assert attrs["media-col-database"][0]["media-size"][0] == {"x-dimension": [4000], "y-dimension": [1200]}
    sizes = [(m["x-dimension"][0], m["y-dimension"][0]) for m in attrs["media-size-supported"]]
    assert (4000, 1200) in sizes and (1200, 4000) in sizes                 # both orientations
    assert ((500, 12000), (500, 30000)) in sizes                           # free custom range
    assert "custom_min_5x5mm" in attrs["media-supported"] and "custom_max_120x300mm" in attrs["media-supported"]
    st, d = post(printer, request(SP.OP_GET_PRINTER, SP.attr(SP.KEYWORD, "requested-attributes", "printer-state")))
    assert list(SP.group(SP.parse_request(d)[3], 0x04)) == ["printer-state"]


def test_pyipp_can_read_attributes(printer):
    parser = pytest.importorskip("pyipp.parser")
    st, d = post(printer, request(SP.OP_GET_PRINTER))
    info = parser.parse(d)["printers"][0]
    assert info["printer-name"] == "Sayrin PrintX" and info["printer-resolution-supported"] == (300, 300, 3)


def test_print_job_chunked_with_copies(printer):
    doc = pwg([sample(), sample()], 1, 3)
    attrs = SP.attr(SP.NAME, "job-name", "Invoice.docx") + b"\x02" + SP.attr(SP.INT, "copies", 3)
    st, d = post(printer, request(SP.OP_PRINT_JOB, attrs, doc), chunked=True, expect=True)
    assert st == 200 and status(d) == SP.OK
    pages, copies, name = printer.got[0]
    assert len(pages) == 2 and copies == 3 and name == "Invoice.docx"
    job = SP.group(SP.parse_request(d)[3], 0x02)
    st, d = post(printer, request(SP.OP_GET_JOB, SP.attr(SP.INT, "job-id", job["job-id"][0])))
    assert SP.group(SP.parse_request(d)[3], 0x02)["job-state"] == [9]
    st, d = post(printer, request(SP.OP_GET_JOBS, SP.attr(SP.KEYWORD, "which-jobs", "completed")))
    assert status(d) == SP.OK


def test_errors(printer):
    assert status(post(printer, request(SP.OP_PRINT_JOB, b"", b"%PDF-1.7 ..."))[1]) == SP.FORMAT_NOT_SUPPORTED
    assert status(post(printer, request(0x1234))[1]) == SP.OP_NOT_SUPPORTED
    assert status(post(printer, b"\x02\x00")[1]) == SP.BAD_REQUEST
    assert status(post(printer, request(SP.OP_GET_JOB, SP.attr(SP.INT, "job-id", 999)))[1]) == SP.NOT_FOUND
    assert printer.got == []


def test_raw_socket_expect_continue_and_keepalive(printer):
    body = request(SP.OP_GET_PRINTER)
    s = socket.create_connection(("127.0.0.1", printer.port), timeout=5)
    s.sendall(b"POST /ipp/print HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/ipp\r\n"
              b"Expect: 100-continue\r\nContent-Length: %d\r\n\r\n" % len(body))
    assert s.recv(64).startswith(b"HTTP/1.1 100")
    s.sendall(body)
    time.sleep(0.3)
    first = s.recv(100000)
    assert b"200 OK" in first.split(b"\r\n")[0]
    s.sendall(b"POST /ipp/print HTTP/1.1\r\nHost: localhost\r\nContent-Length: %d\r\n\r\n" % len(body) + body)
    time.sleep(0.3)
    assert s.recv(100000).startswith(b"HTTP/1.1 200")
    s.close()


def test_port_in_use_falls_back():
    blocker = socket.socket()
    blocker.bind(("127.0.0.1", 0)); blocker.listen()
    busy = blocker.getsockname()[1]
    p = SP.SystemPrinter(lambda *a: None, port=busy)
    assert not p.start() and p.last_error                       # non-default port: no silent fallback
    blocker.close()



def test_clipped_page_detection():
    ok = Image.new("L", (472, 142), 255); ImageDraw.Draw(ok).rectangle((10, 10, 400, 120), fill=0)
    assert not SP.page_looks_clipped(ok)
    cut = Image.new("L", (142, 472), 255); ImageDraw.Draw(cut).rectangle((40, 20, 141, 120), fill=0)
    assert SP.page_looks_clipped(cut)                  # ink runs into the right edge (like the Nexus case)
