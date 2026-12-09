# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Collect the finished installers into dist/release and write SHA256 checksums.
    python tools/package_release.py Windows|macOS|Linux
Windows: PrintX-Setup-x.y.z.exe + a portable zip;  macOS: .dmg;  Linux: .AppImage + quick installer."""
import hashlib
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VER = re.search(r'__version__\s*=\s*"([^"]+)"', (ROOT / "printx" / "__init__.py").read_text()).group(1)
osname = sys.argv[1] if len(sys.argv) > 1 else "build"
dist, out = ROOT / "dist", ROOT / "dist" / "release"
shutil.rmtree(out, ignore_errors=True)
out.mkdir(parents=True)

files = []
if (dist / "PrintX").is_dir():                       # licence and credit travel with every build
    for f in ("LICENSE", "NOTICE", "README.md", "SECURITY.md"):
        shutil.copy(ROOT / f, dist / "PrintX" / f)
if osname.lower().startswith("win"):
    files += list(dist.glob(f"PrintX-Setup-{VER}.exe"))
    files.append(Path(shutil.make_archive(str(out / f"PrintX-{VER}-Windows-portable"), "zip", dist, "PrintX")))
elif osname.lower() in ("macos", "darwin"):
    files += list(dist.glob(f"PrintX-{VER}-macOS.dmg"))
elif osname.lower() == "linux":
    files += list(dist.glob(f"Sayrin_PrintX-{VER}-x86_64.AppImage")) + list(dist.glob("install-printx-linux.sh"))
else:
    files.append(Path(shutil.make_archive(str(out / f"PrintX-{VER}-{osname}"), "zip", dist, "PrintX")))

lines = []
for f in files:
    if f.parent != out:
        f = Path(shutil.copy(f, out / f.name))
    lines.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n")
if not lines:
    sys.exit("no installer found in dist/ - build first")
(out / f"SHA256SUMS-{osname}.txt").write_text("".join(lines))
print("".join(lines), end="")
