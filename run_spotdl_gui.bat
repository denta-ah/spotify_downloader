
@echo off
title Spotify Downloader
cd /d "%~dp0"

py --version >nul 2>&1
if errorlevel 1 (
    echo Python tidak ditemukan!
    echo Pastikan Python sudah terinstal.
    pause
    exit /b 1
)

py spotdl_gui.py

echo.
pause
