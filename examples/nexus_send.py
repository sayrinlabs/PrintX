# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""How another program (e.g. Sayrin Nexus) opens PrintX with data.

    from nexus_send import open_in_printx
    open_in_printx(label_dict, rows=[{"kod": "ABC-001"}, {"kod": "ABC-002"}])

PrintX starts if it is not running; if it is already open the label appears in the same window.
"""
import json
import subprocess
import sys
import tempfile


def build_payload(label: dict, rows=None, auto_print=False) -> dict:
    """label: a PrintX label dict (see README) - or use build_image_payload for ready-made pictures."""
    return {"label": label, "rows": rows or [], "auto_print": auto_print}


def build_image_payload(png_base64_list, dpi=300, auto_print=False) -> dict:
    return {"images": list(png_base64_list), "dpi": dpi, "auto_print": auto_print}


def open_in_printx(payload: dict, command=None):
    """command: how to start PrintX, e.g. ["C:/Tools/PrintX/PrintX.exe"]; default: python -m printx"""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    subprocess.Popen((command or [sys.executable, "-m", "printx"]) + ["--open", f.name])
    return f.name


if __name__ == "__main__":
    demo = {"name": "demo", "width": 40, "height": 12, "dpi": 300, "elements": [
        {"type": "text", "x": 12, "y": 2, "w": 27, "h": 8, "text": "{{kod}}", "bold": True, "size": 14},
        {"type": "qr", "x": 1, "y": 1, "w": 10, "h": 10, "data": "{{kod}}"}]}
    open_in_printx(build_payload(demo, rows=[{"kod": "ABC-001"}, {"kod": "ABC-002"}]))
