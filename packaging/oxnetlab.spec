# PyInstaller spec for the OxNetLab portable Windows build.
# Run via scripts/package_windows.py (do not invoke pyinstaller by hand unless you know the layout).
from __future__ import annotations

import sys
from pathlib import Path

from PyInstaller.building.api import COLLECT, EXE, PYZ
from PyInstaller.building.build_main import Analysis
from PyInstaller.utils.hooks import collect_all, collect_submodules

SPEC_DIR = Path(SPEC).resolve().parent
PROJECT = SPEC_DIR.parent
BACKEND = PROJECT / "backend"
FRONTEND_DIST = PROJECT / "frontend" / "dist"
ENTRY = BACKEND / "oxnetlab_entry.py"
VERSION_FILE = SPEC_DIR / "version_info.txt"

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

datas = []
binaries = []
hiddenimports = collect_submodules("app")

for package in ("uvicorn", "webview", "pydantic", "starlette", "anyio", "websockets"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(package)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

hiddenimports += [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "sqlalchemy.dialects.sqlite",
    "psutil",
    "httpx",
    "httpcore",
    "dotenv",
    "multipart",
    "app.main",
    "app.desktop",
]

if FRONTEND_DIST.is_dir():
    datas.append((str(FRONTEND_DIST), "frontend/dist"))

block_cipher = None

a = Analysis(
    [str(ENTRY)],
    pathex=[str(BACKEND)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "tkinter", "_tkinter", "unittest", "numpy", "pandas"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="OxNetLab",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=str(VERSION_FILE) if VERSION_FILE.is_file() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="OxNetLab",
)
