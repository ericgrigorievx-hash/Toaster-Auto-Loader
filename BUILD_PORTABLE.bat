@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv
  if errorlevel 1 goto :error
)

call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
if errorlevel 1 goto :error
pip install -r requirements.txt
if errorlevel 1 goto :error
python -m unittest discover -s tests -v
if errorlevel 1 goto :error
pyinstaller PuckGeneralEvents.spec --noconfirm --clean
if errorlevel 1 goto :error

echo.
echo Portable application created in:
echo %CD%\dist\PuckGeneralEvents
echo.
pause
exit /b 0

:error
echo.
echo Build failed.
pause
exit /b 1
