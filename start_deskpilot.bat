@echo off
setlocal EnableExtensions EnableDelayedExpansion
title DeskPilot - Setup & Safe Launcher
cd /d "%~dp0"

echo ================================================================
echo                  DeskPilot v2.0.0 Launcher
echo ================================================================
echo.

set "REQ_IMPORTS=import tkinter, customtkinter, pyautogui, pyperclip, keyboard, PIL, darkdetect, pygetwindow, pygments"
set "REQ_PKGS=setuptools wheel packaging customtkinter pyautogui pyperclip keyboard pillow darkdetect pygetwindow pygments"
set "FORCE_REPAIR=0"
if /I "%~1"=="--repair" set "FORCE_REPAIR=1"
if /I "%~1"=="--reinstall" set "FORCE_REPAIR=1"

:: ----------------------------------------------------------------
:: 1. Locate genuine Python (skip Microsoft Store WindowsApps stub)
:: ----------------------------------------------------------------
set "PY_EXE="

for /f "delims=" %%I in ('where python 2^>nul') do (
    if not defined PY_EXE (
        echo "%%I" | findstr /I "WindowsApps" >nul
        if errorlevel 1 (
            call :TEST_PYTHON "%%I"
            if !errorlevel! equ 0 set "PY_EXE=%%I"
        )
    )
)

if not defined PY_EXE (
    for /f "delims=" %%I in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do (
        if not defined PY_EXE (
            call :TEST_PYTHON "%%I"
            if !errorlevel! equ 0 set "PY_EXE=%%I"
        )
    )
)

if not defined PY_EXE (
    for %%D in (
        "%LOCALAPPDATA%\Programs\Python"
        "%ProgramFiles%"
        "%ProgramFiles(x86)%"
        "C:\Python313" "C:\Python312" "C:\Python311" "C:\Python310"
    ) do (
        if exist "%%~D\python.exe" if not defined PY_EXE (
            call :TEST_PYTHON "%%~D\python.exe"
            if !errorlevel! equ 0 set "PY_EXE=%%~D\python.exe"
        )
        for /d %%S in ("%%~D\Python3*") do (
            if exist "%%~S\python.exe" if not defined PY_EXE (
                call :TEST_PYTHON "%%~S\python.exe"
                if !errorlevel! equ 0 set "PY_EXE=%%~S\python.exe"
            )
        )
    )
)

if not defined PY_EXE (
    echo [ERROR] A working Python 3.10+ installation with Tkinter was not found.
    echo.
    echo Please install Python 3.10 - 3.13 from:
    echo   https://www.python.org/downloads/
    echo Ensure [x] "Add python.exe to PATH" and [x] "tcl/tk and IDLE" are checked.
    pause
    exit /b 1
)

echo [1/4] Python ready: "%PY_EXE%"
"%PY_EXE%" --version
echo.

:: ----------------------------------------------------------------
:: 2. Fast-path: if base Python or existing venv already has all packages
:: ----------------------------------------------------------------
set "VENV_DIR="
set "RUN_PY="

if "%FORCE_REPAIR%"=="0" (
    if exist "%~dp0venv\Scripts\python.exe" (
        "%~dp0venv\Scripts\python.exe" -c "%REQ_IMPORTS%" >nul 2>&1
        if !errorlevel! equ 0 (
            set "VENV_DIR=%~dp0venv"
            set "RUN_PY=%~dp0venv\Scripts\python.exe"
            echo [2/4] Local virtual environment already has all dependencies.
            goto :LAUNCH_APP
        )
    )
    if exist "%LOCALAPPDATA%\DeskPilot\venv\Scripts\python.exe" (
        "%LOCALAPPDATA%\DeskPilot\venv\Scripts\python.exe" -c "%REQ_IMPORTS%" >nul 2>&1
        if !errorlevel! equ 0 (
            set "VENV_DIR=%LOCALAPPDATA%\DeskPilot\venv"
            set "RUN_PY=%LOCALAPPDATA%\DeskPilot\venv\Scripts\python.exe"
            echo [2/4] User virtual environment already has all dependencies.
            goto :LAUNCH_APP
        )
    )
)

:: ----------------------------------------------------------------
:: 3. Select a writable venv location (app folder -> LOCALAPPDATA fallback)
:: ----------------------------------------------------------------
call :CHECK_WRITABLE "%~dp0"
if !errorlevel! equ 0 (
    set "VENV_DIR=%~dp0venv"
) else (
    echo [NOTICE] Folder "%~dp0" is read-only or restricted; using "%LOCALAPPDATA%\DeskPilot\venv".
    if not exist "%LOCALAPPDATA%\DeskPilot" mkdir "%LOCALAPPDATA%\DeskPilot" >nul 2>&1
    set "VENV_DIR=%LOCALAPPDATA%\DeskPilot\venv"
)

if not exist "%VENV_DIR%\Scripts\python.exe" (
    echo [2/4] Creating virtual environment at "%VENV_DIR%"...
    "%PY_EXE%" -m venv "%VENV_DIR%"
    if !errorlevel! neq 0 (
        echo [WARNING] Primary venv creation failed; trying "%LOCALAPPDATA%\DeskPilot\venv"...
        set "VENV_DIR=%LOCALAPPDATA%\DeskPilot\venv"
        if not exist "%LOCALAPPDATA%\DeskPilot" mkdir "%LOCALAPPDATA%\DeskPilot" >nul 2>&1
        "%PY_EXE%" -m venv "%VENV_DIR%"
        if !errorlevel! neq 0 (
            echo [WARNING] Cannot create venv cleanly; falling back to per-user Python site install.
            goto :USER_SITE_FALLBACK
        )
    )
) else (
    echo [2/4] Using virtual environment "%VENV_DIR%".
)

set "RUN_PY=%VENV_DIR%\Scripts\python.exe"

:: Ensure pip exists inside venv without self-replacing pip.exe (prevents WinError 5 lock)
"%RUN_PY%" -m pip --version >nul 2>&1
if errorlevel 1 (
    echo [3/4] Bootstrapping pip inside virtual environment...
    "%RUN_PY%" -m ensurepip --upgrade --default-pip >nul 2>&1
    "%RUN_PY%" -m pip --version >nul 2>&1
    if errorlevel 1 (
        echo [WARNING] Pip bootstrap failed in venv; recreating clean venv...
        rmdir /s /q "%VENV_DIR%" >nul 2>&1
        "%PY_EXE%" -m venv "%VENV_DIR%"
        "%RUN_PY%" -m ensurepip --upgrade --default-pip >nul 2>&1
    )
) else (
    echo [3/4] Package installer ready in venv.
)

:: ----------------------------------------------------------------
:: 4. Resilient Dependency Installation (--prefer-binary, retry, per-pkg)
:: ----------------------------------------------------------------
echo [4/4] Installing required packages cleanly...
set "PIP_FLAGS=--disable-pip-version-check --no-input --no-warn-script-location --prefer-binary"

if exist "requirements.txt" (
    "%RUN_PY%" -m pip install %PIP_FLAGS% -r requirements.txt
    if !errorlevel! neq 0 (
        echo [NOTICE] Retrying requirements without cache...
        "%RUN_PY%" -m pip install %PIP_FLAGS% --no-cache-dir --upgrade-strategy only-if-needed -r requirements.txt
    )
) else (
    "%RUN_PY%" -m pip install %PIP_FLAGS% %REQ_PKGS%
)

:: Verify imports; if any package failed, install individually cleanly
"%RUN_PY%" -c "%REQ_IMPORTS%" >nul 2>&1
if errorlevel 1 (
    echo [NOTICE] Verifying and repairing individual packages...
    for %%P in (%REQ_PKGS%) do (
        "%RUN_PY%" -m pip install %PIP_FLAGS% --no-cache-dir %%P
    )
    "%RUN_PY%" -c "%REQ_IMPORTS%" >nul 2>&1
    if errorlevel 1 (
        echo [WARNING] Venv package check incomplete; trying per-user Python fallback...
        goto :USER_SITE_FALLBACK
    )
)

goto :LAUNCH_APP

:: ----------------------------------------------------------------
:: Fallback: User-writable --user install (no Admin / no folder lock)
:: ----------------------------------------------------------------
:USER_SITE_FALLBACK
set "RUN_PY=%PY_EXE%"
"%RUN_PY%" -c "%REQ_IMPORTS%" >nul 2>&1
if !errorlevel! equ 0 goto :LAUNCH_APP

"%RUN_PY%" -m pip --version >nul 2>&1
if errorlevel 1 "%RUN_PY%" -m ensurepip --user >nul 2>&1

echo [4/4] Installing packages into user profile (--user)...
if exist "requirements.txt" (
    "%RUN_PY%" -m pip install --user --disable-pip-version-check --no-input --no-warn-script-location --prefer-binary --no-cache-dir -r requirements.txt
)
"%RUN_PY%" -c "%REQ_IMPORTS%" >nul 2>&1
if errorlevel 1 (
    for %%P in (%REQ_PKGS%) do (
        "%RUN_PY%" -m pip install --user --disable-pip-version-check --no-input --no-warn-script-location --prefer-binary --no-cache-dir %%P
    )
)

"%RUN_PY%" -c "%REQ_IMPORTS%" >nul 2>&1
if errorlevel 1 (
    echo.
    echo [ERROR] Could not import all required DeskPilot packages.
    echo Please ensure internet access is available for first-time setup and run:
    echo   "%RUN_PY%" -m pip install --user -r requirements.txt
    pause
    exit /b 1
)

:: ----------------------------------------------------------------
:: 5. Launch Application
:: ----------------------------------------------------------------
:LAUNCH_APP
echo.
echo ================================================================
echo               Launching DeskPilot v2.0.0...
echo ================================================================
echo.

"%RUN_PY%" -X utf8 main.py
set "APP_EXIT=%errorlevel%"
if not "%APP_EXIT%"=="0" (
    echo.
    echo [NOTICE] DeskPilot exited with code %APP_EXIT%.
    pause
)
exit /b %APP_EXIT%

:: ----------------------------------------------------------------
:: Helpers
:: ----------------------------------------------------------------
:TEST_PYTHON
"%~1" -c "import sys, tkinter; assert sys.version_info >= (3, 10)" >nul 2>&1
exit /b %errorlevel%

:CHECK_WRITABLE
set "PROBE_FILE=%~1.__deskpilot_write_test.tmp"
copy /y nul "%PROBE_FILE%" >nul 2>&1
if errorlevel 1 exit /b 1
del /f /q "%PROBE_FILE%" >nul 2>&1
exit /b 0
