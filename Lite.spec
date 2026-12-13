# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec —— 轻量版：只打包基础图像处理，体积小、启动快。"""

import sys
from pathlib import Path

# --- 收集 Tcl/Tk 资源，避免打包后 tkinter 找不到 tk.tcl ---
datas = []
base_python = Path(sys.base_prefix)
for name, target in (("tcl8.6", "tcl"), ("tk8.6", "tk")):
    src = base_python / "tcl" / name
    if src.exists():
        datas.append((str(src), target))

a = Analysis(
    ["imgproc.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=["PIL._tkinter_finder", "cv2", "numpy"],
    hookspath=[],
    runtime_hooks=[],
    # Lite 版排除 AI 库，保持轻量
    excludes=["torch", "torchvision", "ultralytics", "segment_anything", "matplotlib", "pandas"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="ImgProc_Lite",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon="icon.ico",
)
