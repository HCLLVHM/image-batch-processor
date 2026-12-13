@echo off
chcp 65001 >nul
title Image Batch Processor
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" imgproc.py
) else (
    python imgproc.py
)
if errorlevel 1 pause
