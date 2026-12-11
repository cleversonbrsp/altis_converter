# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller (Windows e Linux). ffmpeg e ffprobe devem estar em build/bin antes do build.

    pyinstaller packaging/altis-converter.spec --noconfirm
"""

import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent  # noqa: F821
APP = ROOT / "altis"
WINDOWS = sys.platform == "win32"
SUFFIX = ".exe" if WINDOWS else ""

binaries = []
for name in ("ffmpeg", "ffprobe"):
    path = ROOT / "build" / "bin" / (name + SUFFIX)
    if not path.is_file():
        raise SystemExit(f"faltando {path}")
    binaries.append((str(path), "."))

if WINDOWS:
    hidden = ["webview.platforms.edgechromium", "webview.platforms.winforms", "clr_loader", "clr"]
else:
    hidden = ["webview.platforms.gtk", "gi", "gi.repository.Gtk", "gi.repository.Gio",
              "gi.repository.GLib", "gi.repository.WebKit2"]

a = Analysis(  # noqa: F821
    [str(APP / "launcher.py")],
    pathex=[str(APP)],
    binaries=binaries,
    datas=[(str(APP / "templates"), "templates"), (str(APP / "static"), "static")],
    hiddenimports=["waitress", *hidden],
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz, a.scripts, [], exclude_binaries=True,
    name="altis-converter", console=False,
    icon=str(ROOT / "assets" / "icon.ico") if WINDOWS else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="altis-converter")  # noqa: F821
