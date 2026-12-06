@echo off
setlocal
if exist "%~dp0install.ps1" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -UI %*
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/install.ps1 | iex"
)
if errorlevel 1 pause
