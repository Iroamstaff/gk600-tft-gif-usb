@echo off
title GK600 - gallery trial
cd /d "%~dp0"
set "PY=%~dp0..\..\restauration\runtime\python\python.exe"
if not exist "%PY%" (
  echo Lance d'abord panneau\GK600-Panel.bat une fois : il prepare Python.
  echo Start panneau\GK600-Panel.bat once first: it gets Python ready.
  echo.
  pause
  exit /b 1
)
"%PY%" "%~dp0try_gallery.py" %*
echo.
pause
