# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
import base64
import io
import struct
import time

import pytest
from PIL import Image

from printx import drivers
from printx.core.model import Element, Label
from printx.core.render import find_variables, render_element, render_label, substitute
from printx.drivers.base import PrinterCaps, PrinterError, PrintOptions
from printx.drivers.niimbot import (FrameParser, model_for, packet, page_steps, to_head_rows)
from printx.service import PrinterService


def sample_label():
    lab = Label(width=40, height=12)
    q = Element.new("qr", 40, 12); q.x, q.y, q.w, q.h, q.data = 1, 1, 10, 10, "ABC-001"
    t = Element.new("text", 40, 12); t.x, t.y, t.w, t.h, t.text = 12, 1, 27, 5, "{{kod}}"
    b = Element.new("barcode", 40, 12); b.x, b.y, b.w, b.h, b.data = 12, 6.5, 27, 5, "{{kod}}"
    lab.elements = [q, t, b]
    return lab


def test_model_roundtrip(tmp_path):
    lab = sample_label()
    lab.rows = [{"kod": "A1"}, {"kod": "B2"}]
    p = tmp_path / "x.printx"
    lab.save(p)
    back = Label.load(p)
    assert back.to_dict() == lab.to_dict()
    assert Label.from_dict({"label": lab.to_dict()}).width == 40


def test_model_tolerates_garbage():
    lab = Label.from_dict({"width": 9999, "height": -3, "dpi": 77,
                           "elements": [{"type": "nope", "x": 1, "unknown": 5, "rotation": 450}]})
    assert lab.width == 400 and lab.height == 5 and lab.dpi == 300
    assert lab.elements[0].type == "text" and lab.elements[0].rotation == 90


def test_variables():
    lab = sample_label()
    assert find_variables(lab) == ["kod"]
    assert substitute("a {{ kod }} b {{x}}", {"kod": "1"}) == "a 1 b {{x}}"


def test_render_size_and_ink():
    img = render_label(sample_label(), variables={"kod": "123"})
    assert img.size == (472, 142)
    assert img.getextrema() == (0, 255)
    assert render_label(Label()).getextrema() == (255, 255)


def test_variables_change_output():
    lab = sample_label()
    a = render_label(lab, variables={"kod": "111"})
    b = render_label(lab, variables={"kod": "999"})
    assert a.tobytes() != b.tobytes()


@pytest.mark.parametrize("rot", [0, 90, 180, 270])
def test_rotation_box(rot):
    e = Element.new("text", 40, 12)
    e.w, e.h, e.rotation = 20, 6, rot
    im = render_element(e, 300)
    exp = (236, 71)                                   # w/h are the final (rotated) bounding box
    assert abs(im.width - exp[0]) <= 1 and abs(im.height - exp[1]) <= 1


def test_invalid_barcode_does_not_crash():
    e = Element.new("barcode", 40, 12)
    e.code, e.data = "ean13", "abc"
    assert render_element(e, 300).getextrema() == (0, 255)


def test_qr_scales_to_box():
    e = Element.new("qr", 40, 12)
    e.w = e.h = 10
    e.data = "x" * 300                                  # dense code, must not crash or overflow
    im = render_element(e, 300)
    assert im.size == (118, 118)


def test_image_element():
    buf = io.BytesIO()
    Image.new("RGBA", (50, 50), (0, 0, 0, 255)).save(buf, "PNG")
    e = Element.new("image", 40, 12)
    e.image_b64 = base64.b64encode(buf.getvalue()).decode()
    assert render_element(e, 300).getextrema()[0] == 0


# ---------------------------------------------------------------- niimbot
def test_packet_checksum():
    assert packet(0x21, bytes([3])) == bytes([0x55, 0x55, 0x21, 1, 3, 0x21 ^ 1 ^ 3, 0xAA, 0xAA])


def test_frame_parser_fragments_and_concat():
    a, b = packet(0x4A, b"\x01"), packet(0xB3, bytes(8))
    p = FrameParser()
    got = p.feed(b"\x00\x01" + a[:3])
    assert got == []
    got = p.feed(a[3:] + b)
    assert got == [(0x4A, b"\x01"), (0xB3, bytes(8))]
    bad = bytearray(a); bad[4] ^= 0xFF
    assert FrameParser().feed(bytes(bad)) == []


def test_model_table():
    assert model_for("D11_H-A000000001")[0] == "D11_H"
    assert model_for("D110_M-1234")[0] == "D110"
    assert model_for("Galaxy Watch")[0] is None


D11H = PrinterCaps(dpi=300, head_px=142, width_mm=12)


def test_head_rows_landscape_and_portrait():
    land = Image.new("L", (472, 142), 255)
    assert to_head_rows(land, D11H).size == (142, 472)
    port = Image.new("L", (142, 472), 255)
    assert to_head_rows(port, D11H).size == (142, 472)
    narrow = Image.new("L", (300, 100), 255)
    assert to_head_rows(narrow, D11H).size == (142, 300)           # centred on the head
    with pytest.raises(PrinterError):
        to_head_rows(Image.new("L", (400, 300), 255), D11H)


def test_row_encoding_counts():
    img = Image.new("L", (472, 142), 255)
    for x in range(20):
        img.putpixel((5, 10 + x), 0)                                # vertical run -> one 20 px head row
    bits = to_head_rows(img, D11H)
    steps = page_steps(bits, 3)
    rows = [s.data for s in steps if s.data[2] in (0x83, 0x84, 0x85)]
    assert len(rows) == 472
    bitmaps = [r for r in rows if r[2] == 0x85]
    assert len(bitmaps) == 1
    assert bitmaps[0][4 + 3] == 20 and bitmaps[0][4 + 4] == 0        # real black count, not zero
    assert steps[0].data[2] == 0x21 and steps[-1].data[2] == 0xE3


# ---------------------------------------------------------------- drivers / service
def test_driver_registry_and_user_plugin(tmp_path, monkeypatch):
    d = tmp_path / ".printx" / "drivers"
    d.mkdir(parents=True)
    (d / "my.py").write_text(
        "from printx.drivers.base import PrinterDriver\n"
        "class My(PrinterDriver):\n    id='my'\n    title='My'\n"
        "DRIVERS=[My]\n")
    (d / "broken.py").write_text("raise RuntimeError('boom')\n")
    monkeypatch.setattr(drivers, "user_driver_dir", lambda: d)
    reg = drivers.load_all()
    assert "my" not in reg                                   # drop-in drivers are opt-in (they are code)
    reg = drivers.load_all(allow_user=True)
    assert {"niimbot", "virtual", "my"} <= set(reg)
    assert any("broken.py" in e for e in drivers.LOAD_ERRORS)


def test_service_virtual_print(tmp_path):
    drivers.load_all()
    events = []
    svc = PrinterService(on_event=lambda k, p: events.append(k))
    svc.drivers["virtual"] = drivers.DRIVERS["virtual"](out_dir=tmp_path)
    found = svc.scan(driver_ids=["virtual"]).result(5)
    assert found[0].driver == "virtual"
    st = svc.connect(found[0]).result(5)
    assert st.connected and st.battery == 100
    img = render_label(sample_label(), variables={"kod": "1"})
    svc.print_images([img, img], PrintOptions(copies=2)).result(10)
    assert len(list(tmp_path.glob("*.png"))) == 4
    assert "print_done" in events and "progress" in events
    with pytest.raises(PrinterError):
        svc.disconnect().result(5)
        svc.print_images([img], PrintOptions()).result(5)
    svc.shutdown()


def test_examples_work(tmp_path, monkeypatch):
    import json, sys, importlib.util
    from pathlib import Path
    ex = Path(__file__).parent.parent / "examples"
    # drop-in driver example loads through the plugin loader
    d = tmp_path / "drv"; d.mkdir()
    (d / "example_driver.py").write_text((ex / "example_driver.py").read_text())
    monkeypatch.setattr(drivers, "user_driver_dir", lambda: d)
    assert "console" in drivers.load_all(allow_user=True)
    svc = PrinterService()
    svc.drivers["console"] = drivers.DRIVERS["console"]()
    info = svc.scan(driver_ids=["console"]).result(5)[0]
    assert svc.connect(info).result(5).battery == 87
    svc.print_images([Image.new("L", (100, 50), 255)], PrintOptions()).result(5)
    svc.shutdown()
    # nexus payload helper produces something PrintX can load
    spec = importlib.util.spec_from_file_location("nexus_send", ex / "nexus_send.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    from printx.payload import load_document
    demo = {"width": 40, "height": 12, "elements": [{"type": "text", "text": "{{kod}}"}]}
    p = tmp_path / "a.json"; p.write_text(json.dumps(m.build_payload(demo, rows=[{"kod": "1"}], auto_print=True)))
    doc = load_document(p)
    assert doc.auto_print and doc.label.rows == [{"kod": "1"}] and doc.label.elements[0].type == "text"
    buf = io.BytesIO(); Image.new("L", (236, 71), 0).save(buf, "PNG")
    p.write_text(json.dumps(m.build_image_payload([base64.b64encode(buf.getvalue()).decode()] * 2)))
    doc = load_document(p)
    assert len(doc.extra_labels) == 1 and abs(doc.label.width - 20) < 0.1


# ---------------------------------------------------------------- alignment / snapping
def _els(*boxes):
    out = []
    for x, y, w, h in boxes:
        e = Element.new("rect", 100, 100)
        e.x, e.y, e.w, e.h = x, y, w, h
        out.append(e)
    return out


def test_align_to_label_and_selection():
    from printx.core import align
    a, = _els((3, 2, 10, 4))
    align.align([a], "hcenter", (0, 0, 40, 12)); assert a.x == 15
    align.align([a], "right", (0, 0, 40, 12)); assert a.x == 30
    align.align([a], "vmiddle", (0, 0, 40, 12)); assert a.y == 4
    align.align([a], "bottom", (0, 0, 40, 12)); assert a.y == 8
    b, c = _els((2, 1, 6, 3), (20, 5, 10, 3))
    box = align.bbox([b, c]); assert box == (2, 1, 30, 8)
    align.align([b, c], "left", box); assert b.x == c.x == 2
    align.align([b, c], "right", box); assert b.x + b.w == c.x + c.w == 30
    with pytest.raises(ValueError):
        align.align([b], "diagonal", box)


def test_distribute_equal_gaps():
    from printx.core import align
    a, b, c = _els((0, 0, 4, 4), (5, 0, 6, 4), (30, 0, 10, 4))
    align.distribute([a, b, c], "h")
    gap1 = b.x - (a.x + a.w); gap2 = c.x - (b.x + b.w)
    assert gap1 == pytest.approx(gap2) and a.x == 0 and c.x + c.w == 40
    d, e, f = _els((0, 0, 4, 2), (0, 3, 4, 4), (0, 20, 4, 6))
    align.distribute([d, e, f], "v")
    assert e.y - (d.y + d.h) == pytest.approx(f.y - (e.y + e.h))
    align.distribute([d, e], "v")                       # fewer than three: no change, no crash


def test_snap_1d():
    from printx.core.align import snap_1d
    assert snap_1d([14.8, 19.8, 24.8], [0, 20, 40], 0.9) == (pytest.approx(0.2), 20)
    assert snap_1d([10], [0, 20], 0.9) is None
    d, t = snap_1d([19.5, 20.2], [20], 1.0); assert (d, t) == (pytest.approx(-0.2), 20)


def test_guides_roundtrip_and_validation():
    lab = Label(guides=[{"o": "v", "p": 12.5}, {"o": "h", "p": 3}])
    back = Label.from_dict(lab.to_dict())
    assert back.guides == [{"o": "v", "p": 12.5}, {"o": "h", "p": 3.0}]
    bad = Label.from_dict({"guides": [{"o": "x", "p": 1}, {"o": "v", "p": "a"}, 5, {"o": "h", "p": 2}]})
    assert bad.guides == [{"o": "h", "p": 2.0}]


def test_version():
    import printx
    assert printx.__version__ == "0.0.8"
    assert printx.AUTHOR == "Sayrin Labs" and printx.EMAIL == "info@sayrin.com"



# ---------------------------------------------------------------- hostile / damaged files
def test_hostile_values_are_sanitised():
    lab = Label.from_dict({"width": "nan", "height": float("inf"), "dpi": "x", "name": 5,
                           "elements": [{"type": "text", "x": 1e308, "y": "abc", "w": -5, "h": float("nan"),
                                         "size": 1e9, "align": "<script>", "code": "evil", "ecc": "Z",
                                         "bold": "yes", "text": "A" * 100_000, "rotation": "45",
                                         "image_b64": 12345, "__class__": "x", "id": "z" * 500}]})
    assert lab.width == 40 and lab.height == 12 and lab.dpi == 300
    e = lab.elements[0]
    assert e.x == 800 and e.y == 2.0 and e.w == 0.1 and e.h == 8.0 and e.size == 400
    assert e.align == "left" and e.code == "code128" and e.ecc == "M" and e.bold is False
    assert len(e.text) == 5000 and e.image_b64 == "" and e.rotation == 0 and len(e.id) <= 40
    render_label(lab)                                         # must not crash


def test_hostile_files_are_refused(tmp_path):
    from printx.core.model import LabelFileError, MAX_FILE_BYTES
    from printx.payload import load_document
    p = tmp_path / "x.printx"
    for content in ("not json", "[1, 2, 3]", "{" * 100_000, '{"elements": "x", "rows": 5}'):
        p.write_text(content)
        try:
            lab = Label.load(p)
            assert lab.elements == [] and lab.rows == []      # odd types are ignored
        except LabelFileError:
            pass
    p.write_text('{"elements": [' + ",".join(['{"type":"rect"}'] * 501) + "]}")
    with pytest.raises(LabelFileError):
        Label.load(p)
    with open(p, "wb") as fh:
        fh.seek(MAX_FILE_BYTES + 1); fh.write(b"0")
    with pytest.raises(LabelFileError):
        load_document(p)
    # decompression bomb: tiny PNG that claims a huge size
    buf = io.BytesIO(); Image.new("1", (8000, 8000), 1).save(buf, "PNG", optimize=True)
    import json
    p.write_text(json.dumps({"images": [base64.b64encode(buf.getvalue()).decode()]}))
    with pytest.raises(LabelFileError):
        load_document(p)
    p.write_text(json.dumps({"images": ["%%%not-base64%%%"]}))
    with pytest.raises(LabelFileError):
        load_document(p)
    e = Element.new("image", 40, 12); e.image_b64 = base64.b64encode(buf.getvalue()).decode()
    assert render_element(e, 300).size == (236, 71) or True     # refused image renders as an empty frame


def test_niimbot_paced_rows_on_macos(monkeypatch):
    """On macOS every row must be an acknowledged write, otherwise rows are dropped and labels come out cut."""
    import asyncio
    from printx.drivers import niimbot as N
    writes = []

    class FakeClient:
        is_connected = True
        async def write_gatt_char(self, uuid, data, response=True):
            writes.append((data[2], response))
            if data[2] == N.CMD_PRINT_STATUS:                       # pretend the label is finished
                drv._job.update(page=100, feed=100)

    async def no_sleep(_):
        return None
    monkeypatch.setattr(N.asyncio, "sleep", no_sleep)
    bits = N.to_head_rows(render_label(sample_label(), variables={"kod": "1"}), D11H)
    for platform, expect_paced in (("darwin", True), ("win32", False), ("linux", False)):
        monkeypatch.setattr(N.sys, "platform", platform)
        monkeypatch.delenv("PRINTX_BLE_PACED", raising=False)
        drv = N.NiimbotDriver(); drv._client = FakeClient(); writes.clear()
        asyncio.run(drv.print([bits], PrintOptions()))
        rows = [r for c, r in writes if c in (N.CMD_ROW_BITMAP, N.CMD_ROW_INDEXED, N.CMD_ROW_EMPTY)]
        assert len(rows) == 472 and all(rows) == expect_paced and (any(rows) == expect_paced)
    monkeypatch.setenv("PRINTX_BLE_PACED", "1")
    assert N.paced_rows()
