@echo off
title PakBrand AI — Brand Authentication Platform
cd /d "%~dp0"

echo ========================================================
echo   PakBrand AI — Verify with Confidence
echo   A Secure AI-Based Multi-Factor Brand Authentication
echo ========================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found.
    echo Run setup.ps1 first in PowerShell:
    echo     powershell -ExecutionPolicy Bypass -File setup.ps1
    pause
    exit /b 1
)

if not exist "assets\models\best.pt" (
    echo [ERROR] Trained model assets not found in assets\models\.
    echo Ensure PakBrand_AI_Final.zip has been extracted into assets\.
    pause
    exit /b 1
)

echo Launching Streamlit server on LAN & Localhost (port 8501)...
echo   Local:  http://localhost:8501
echo   iPhone: check Settings page for your Wi-Fi LAN URL & connection-test QR!
echo Press Ctrl+C in this window to stop the server.
echo.
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --browser.gatherUsageStats false
pause
