@echo off
setlocal
if exist "%~dp0install-ytdlp.ps1" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-ytdlp.ps1" %*
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/install-ytdlp.ps1 | iex"
)
echo.
pause
