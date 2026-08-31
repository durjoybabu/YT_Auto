@echo off
title YouTube Automation — Build .exe
color 0A

echo.
echo ============================================
echo   YouTube Automation — Desktop App Builder
echo ============================================
echo.

:: Step 1 — ensure dependencies
echo [1/3] Installing dependencies...
pip install customtkinter pillow pyinstaller --quiet
if errorlevel 1 (
    echo ERROR: pip install failed. Make sure Python is installed and on PATH.
    pause
    exit /b 1
)
echo       Done.
echo.

:: Step 2 — run PyInstaller
echo [2/3] Building executable with PyInstaller...
pyinstaller ^
    --onefile ^
    --windowed ^
    --name "YouTube Automation" ^
    --add-data "config.json;." ^
    --add-data "input;input" ^
    --hidden-import customtkinter ^
    --hidden-import PIL ^
    --hidden-import PIL._imaging ^
    --collect-all customtkinter ^
    main.py

if errorlevel 1 (
    echo ERROR: PyInstaller build failed. See above for details.
    pause
    exit /b 1
)
echo       Done.
echo.

:: Step 3 — copy config to dist so the .exe finds it at runtime
echo [3/3] Copying runtime files to dist\...
if not exist "dist\input" mkdir "dist\input"
if not exist "dist\output" mkdir "dist\output"
copy /Y "config.json" "dist\config.json" >nul 2>&1
echo       Done.
echo.

echo ============================================
echo   Build complete!
echo   Your .exe is at:  dist\YouTube Automation.exe
echo ============================================
echo.
pause
