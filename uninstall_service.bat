@echo off
REM ===========================================================================
REM uninstall_service.bat - Stop and remove the DMT_FILE_REMOVE Windows service.
REM
REM Removes the NSSM service registration and the installed exe. By default it
REM KEEPS config + logs; pass --purge to delete the whole install dir too.
REM
REM Run as Administrator:  uninstall_service.bat [--purge]
REM ===========================================================================
setlocal enabledelayedexpansion

cd /d "%~dp0"

if not defined SERVICE_NAME set "SERVICE_NAME=DMT_FILE_REMOVE"
if not defined INSTALL_DIR set "INSTALL_DIR=%ProgramData%\DMT-FILE-REMOVE"
set "APP_NAME=DMT_FILE_REMOVE"
set "PURGE=0"
if /i "%~1"=="--purge" set "PURGE=1"

REM Require administrator privileges.
net session >nul 2>&1
if errorlevel 1 (
    echo ERROR: must run as Administrator. Right-click - Run as administrator. 1>&2
    exit /b 1
)

if not defined NSSM set "NSSM=nssm"
"%NSSM%" version >nul 2>&1
if errorlevel 1 (
    echo ERROR: nssm not found. Add nssm.exe to PATH or set NSSM=C:\path\to\nssm.exe 1>&2
    exit /b 1
)

echo ==^> Stopping and removing service "%SERVICE_NAME%"
"%NSSM%" stop "%SERVICE_NAME%" >nul 2>&1
"%NSSM%" remove "%SERVICE_NAME%" confirm

if "%PURGE%"=="1" (
    echo ==^> Purging install directory %INSTALL_DIR% ^(config + logs included^)
    if exist "%INSTALL_DIR%" rmdir /s /q "%INSTALL_DIR%"
) else (
    echo ==^> Removing installed exe only ^(config + logs kept in %INSTALL_DIR%^)
    if exist "%INSTALL_DIR%\%APP_NAME%.exe" del /q "%INSTALL_DIR%\%APP_NAME%.exe"
)

echo.
echo ==^> Uninstalled: %SERVICE_NAME%
if "%PURGE%"=="0" echo     Config/logs left in %INSTALL_DIR% - run with --purge to remove them too.

endlocal
