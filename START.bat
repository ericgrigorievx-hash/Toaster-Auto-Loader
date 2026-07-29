@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "RUNTIME=%~dp0.runtime"
set "PYTHONW=%RUNTIME%\pythonw.exe"
set "PYTHON=%RUNTIME%\python.exe"

if not exist "%PYTHONW%" (
  echo.
  echo Preparing Puck General Events for the first launch...
  echo This downloads the official signed Python runtime from python.org.
  echo.
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\prepare_runtime.ps1"
  if errorlevel 1 (
    echo.
    echo Failed to prepare the application runtime.
    echo Open runtime-setup-error.txt for details.
    pause
    exit /b 1
  )
)

start "Puck General Events" /D "%~dp0" "%PYTHONW%" "%~dp0run.py"
exit /b 0
