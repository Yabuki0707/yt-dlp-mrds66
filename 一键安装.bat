@echo off
rem mrds66 installer launcher. Starts the local backend and opens the UI window.
title mrds66 installer
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer\server.ps1"
if errorlevel 1 pause
