# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec —— 完整版：捆绑 torch / ultralytics / segment-anything，支持 AI 智能裁切。"""

import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

hidden_imports = ["PIL._tkinter_finder", "torch", "torchvision", "ultralytics", "segment_anything", "cv2", "numpy", "lap"]
hidden_imports += collect_submodules("torch")
hidden_imports += collect_submodules("torchvision")
hidden_imports += collect_submodules("ultralytics")
hidden_imports += collect_submodules("segment_anything")

datas = collect_data_files("torch") + collect_data_files("torchvision")
binaries = collect_dynamic_libs("torch") + collect_dynamic_libs("torchvision")

# --- 收集 Tcl/Tk 资源 ---
base_python = Path(sys.base_prefix)
for name, target in (("tcl8.6", "tcl"), ("tk8.6", "tk")):
    src = base_python / "tcl" / name
    if src.exists():
        datas.append((str(src), target))

a = Analysis(
    ["imgproc.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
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
    name="ImgProc_Multi_AI",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon="icon.ico",
)
