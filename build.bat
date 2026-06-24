@echo off
REM ===========================================================================
REM build.bat - Build DMT_FILE_REMOVE into a standalone .exe with PyInstaller.
REM
REM Produces: dist\DMT_FILE_REMOVE.exe
REM The exe detects sys.frozen and keeps its config + logs next to itself,
REM so deploy the exe into its own folder (see install_service.bat).
REM
REM Usage:
REM   build.bat            Build using a throwaway virtualenv (.build-venv)
REM   build.bat --clean    Remove build artifacts (build, dist, *.spec) and exit
REM ===========================================================================
setlocal enabledelayedexpansion

cd /d "%~dp0"

set "APP_NAME=DMT_FILE_REMOVE"
set "ENTRY=DMT_FILE_REMOVE.py"
set "VENV_DIR=.build-venv"

if /i "%~1"=="--clean" (
    echo ==^> Cleaning build artifacts
    if exist build rmdir /s /q build
    if exist dist rmdir /s /q dist
    if exist "%APP_NAME%.spec" del /q "%APP_NAME%.spec"
    echo ==^> Done.
    exit /b 0
)

REM Pick a python launcher: prefer the py launcher, fall back to python.
where py >nul 2>&1 && (set "PYTHON=py -3") || (set "PYTHON=python")
%PYTHON% --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.8+ and add it to PATH. 1>&2
    exit /b 1
)

echo ==^> Using interpreter:
%PYTHON% --version

if not exist "%VENV_DIR%" (
    echo ==^> Creating build virtualenv at %VENV_DIR%
    %PYTHON% -m venv "%VENV_DIR%"
)
call "%VENV_DIR%\Scripts\activate.bat"

echo ==^> Installing build dependencies
python -m pip install --upgrade pip >nul
python -m pip install pyinstaller >nul
if exist requirements.txt python -m pip install -r requirements.txt >nul

echo ==^> Cleaning previous build output
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist "%APP_NAME%.spec" del /q "%APP_NAME%.spec"

echo ==^> Running PyInstaller
pyinstaller --onefile --clean --noconfirm --name "%APP_NAME%" "%ENTRY%"

call deactivate

if exist "dist\%APP_NAME%.exe" (
    echo.
    echo ==^> Build complete: %CD%\dist\%APP_NAME%.exe
    echo     Install it as a service with: install_service.bat ^(Run as Administrator^)
) else (
    echo ERROR: Build finished but dist\%APP_NAME%.exe was not produced. 1>&2
    exit /b 1
)

endlocal
