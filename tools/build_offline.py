# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Build an offline ("everything inside") PrintX package: a portable CPython with every library already
installed, plus the PrintX source code as plain .py files. The target computer needs no internet and no Python.

    python tools/build_offline.py windows        # -> dist/PrintX-x.y.z-windows-offline.zip
    python tools/build_offline.py linux | macos

Building needs internet once (it downloads a portable Python from python-build-standalone and the wheels
listed in requirements-offline.txt). Cross-building (e.g. the Windows package on Linux) needs `uv`.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.search(r'__version__\s*=\s*"([^"]+)"', (ROOT / "printx" / "__init__.py").read_text()).group(1)
PY, PBS_TAG = "3.12.8", "20250106"
PBS_URL = "https://github.com/astral-sh/python-build-standalone/releases/download/{tag}/cpython-{py}+{tag}-{triple}-install_only.tar.gz"
TARGETS = {   # name: (python-build-standalone triple, uv platform, site-packages inside python/)
    "windows": ("x86_64-pc-windows-msvc", "x86_64-pc-windows-msvc", "Lib/site-packages"),
    "linux": ("x86_64-unknown-linux-gnu", "x86_64-manylinux_2_34", "lib/python3.12/site-packages"),
    "macos": ("aarch64-apple-darwin", "aarch64-apple-darwin", "lib/python3.12/site-packages"),
}
DROP = ["test", "tests", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "__pycache__"]


def download(url: str, dest: Path) -> Path:
    if not dest.exists():
        print("downloading", url)
        tmp = dest.with_suffix(".part")
        with urllib.request.urlopen(url) as r, open(tmp, "wb") as fh:
            shutil.copyfileobj(r, fh)
        tmp.rename(dest)
    return dest


def install_libs(site: Path, uv_platform: str, target: str):
    req = str(ROOT / "requirements-offline.txt")
    uv = shutil.which("uv")
    if uv:
        cmd = [uv, "pip", "install", "--quiet", "--target", str(site), "--python-platform", uv_platform,
               "--python-version", "3.12", "--no-compile", "-r", req]
    else:
        host = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
        if host != target:
            sys.exit("cross-building needs uv:  pip install uv")
        cmd = [sys.executable, "-m", "pip", "install", "--quiet", "--target", str(site), "--no-compile", "-r", req]
    print("installing libraries:", " ".join(cmd[1:4]), "...")
    env = dict(os.environ)
    if target == "macos":
        env.setdefault("MACOSX_DEPLOYMENT_TARGET", "14.0")     # PySide6 ships macOS 14+ wheels only
    subprocess.run(cmd, check=True, env=env)


def build(target: str) -> Path:
    triple, uv_platform, site_rel = TARGETS[target]
    dist = ROOT / "dist"
    cache = dist / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    name = f"PrintX-{VERSION}-{target}-offline"
    out = dist / "offline" / name
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)

    archive = download(PBS_URL.format(tag=PBS_TAG, py=PY, triple=triple), cache / f"cpython-{PY}-{triple}.tar.gz")
    print("unpacking Python", PY)
    with tarfile.open(archive) as tf:                       # archive contains a top-level python/ folder
        tf.extractall(out, filter="data") if sys.version_info >= (3, 12) else tf.extractall(out)
    stdlib = out / "python" / ("Lib" if target == "windows" else "lib/python3.12")
    for d in DROP:                                           # trim things PrintX never uses
        for p in stdlib.glob(d):
            shutil.rmtree(p, ignore_errors=True)
    py = out / "python"
    for junk in list(py.rglob("*.pdb")) + [py / "tcl", py / "include", py / "libs", py / "share"]:
        if junk.is_dir():
            shutil.rmtree(junk, ignore_errors=True)
        elif junk.exists():
            junk.unlink()
    site = out / "python" / site_rel
    site.mkdir(parents=True, exist_ok=True)
    install_libs(site, uv_platform, target)

    app = out / "app"
    shutil.copytree(ROOT / "printx", app / "printx", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for f in ("LICENSE", "NOTICE", "README.md", "SECURITY.md", "CHANGELOG.md"):
        shutil.copy(ROOT / f, out / f)
    off = ROOT / "installer" / "offline"
    shutil.copy(off / "PrintX.pyw", out)
    shutil.copy(off / "OKU-BENI.txt", out)
    if target == "windows":
        for f in ("PrintX.cmd", "Kur.cmd", "Kaldir.cmd"):
            (out / f).write_bytes((off / f).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    else:
        for f in ("printx.sh", "install.sh"):
            shutil.copy(off / f, out / f)
            (out / f).chmod(0o755)

    zpath = dist / f"{name}.zip"
    print("zipping", zpath.name)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(out.rglob("*")):
            info = zipfile.ZipInfo.from_file(p, Path("Sayrin PrintX") / p.relative_to(out))
            if p.is_dir():
                z.writestr(info, b"")
            else:
                info.compress_type = zipfile.ZIP_DEFLATED
                with open(p, "rb") as fh:
                    z.writestr(info, fh.read())
    digest = hashlib.sha256(zpath.read_bytes()).hexdigest()
    (dist / f"{name}.zip.sha256").write_text(f"{digest}  {zpath.name}\n")
    print(f"done: {zpath} ({zpath.stat().st_size / 1e6:.0f} MB)\nsha256 {digest}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("target", choices=sorted(TARGETS))
    build(ap.parse_args().target)
