@echo off
echo ============================================
echo   Voice Command Assistant - Installer
echo ============================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Download it from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during install.
    pause
    exit /b 1
)

echo [1/2] Installing Python dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies.
    echo You may need to install Visual C++ Build Tools for PyAudio.
    echo Try: pip install pipwin ^&^& pipwin install pyaudio
    pause
    exit /b 1
)

echo.
echo [2/2] Installation complete!
echo.
echo To run the assistant:
echo   python assistant.py
echo.
echo To add to Windows startup (optional):
echo   Run add_to_startup.bat
echo.
pause
