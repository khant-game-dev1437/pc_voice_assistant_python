@echo off
echo Removing Voice Assistant from Windows Startup...
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\VoiceAssistant.vbs" 2>nul
echo Done! Voice Assistant will no longer start on boot.
pause
