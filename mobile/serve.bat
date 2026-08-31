@echo off
title YT Automation — Mobile Server
color 0A

echo.
echo ============================================
echo   YT Automation Mobile App Server
echo ============================================
echo.

:: Get local IP address
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /i "IPv4" ^| findstr /v "127.0.0.1"') do (
    set IP=%%a
    goto :found
)
:found
set IP=%IP:~1%

echo   Your phone must be on the SAME WiFi as this PC.
echo.
echo   Open this URL on your phone (Chrome):
echo.
echo     http://%IP%:8080
echo.
echo   Then tap the menu (3 dots) and choose:
echo   "Add to Home Screen" to install as an app!
echo.
echo   Press Ctrl+C to stop the server.
echo ============================================
echo.

cd /d "%~dp0"
python -m http.server 8080
