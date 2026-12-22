@echo off
chcp 65001 >nul
cd /d "%~dp0"
title e-openote Local Chemistry ELN
python run.py
if errorlevel 1 (
    echo.
    echo [e-openote] Launch failed. Please check that Python and dependencies are installed.
    echo Run: pip install -r requirements.txt
    echo.
    pause
)
