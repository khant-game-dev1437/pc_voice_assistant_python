@echo off
echo ============================================
echo   Adding Voice Assistant to Windows Startup
echo ============================================
echo.

:: Create a VBS script that launches the assistant silently (no cmd window flash)
set "STARTUP_FOLDER=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "VBS_FILE=%STARTUP_FOLDER%\VoiceAssistant.vbs"
set "SCRIPT_DIR=%~dp0"

echo Creating startup script...

(
echo Set WshShell = CreateObject("WScript.Shell"^)
echo WshShell.Run "cmd /c cd /d ""%SCRIPT_DIR%"" && python assistant.py", 1, False
) > "%VBS_FILE%"

echo.
echo Done! Voice Assistant will now start when Windows boots.
echo.
echo Startup script location:
echo   %VBS_FILE%
echo.
echo To remove from startup, run: remove_from_startup.bat
echo.
pause
