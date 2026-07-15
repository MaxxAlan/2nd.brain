# -*- mode: python ; coding: utf-8 -*-
import sys
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# Collect all hidden imports for FastAPI, Uvicorn, LanceDB, Watchdog, Pydantic, Whisper
hidden_imports = collect_submodules('lancedb') + collect_submodules('fastapi') + collect_submodules('app') + [
    'uvicorn', 'sqlite3', 'httpx', 'jinja2', 'watchdog', 'pydantic_settings', 'whisper'
]

# Include frontend static files and migrations if any
added_data = [
    ('frontend/dist', 'frontend/dist'),
]

a = Analysis(
    ['backend/run.py'],
    pathex=['backend'],
    binaries=[],
    datas=added_data,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='2ndBrain',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # Set to True so logs/errors are visible during debugging, can change to False later
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
