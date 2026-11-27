@echo off
setlocal enabledelayedexpansion
title DeskPilot - Setup & Launcher
cd /d "%~dp0"

echo ================================================================
echo                    DeskPilot Launcher
echo ================================================================
echo.

:: 1. Detect Python executable (check 'python' then 'py -3')
set "PY_CMD="
python --version >nul 2>&1
if %errorlevel% equ 0 (
    set "PY_CMD=python"
) else (
    py -3 --version >nul 2>&1
    if !errorlevel! equ 0 (
        set "PY_CMD=py -3"
    )
)

if "%PY_CMD%"=="" (
    echo [ERROR] Python is not installed or not in your system PATH!
    echo.
    echo Please install Python 3.10, 3.11, 3.12, or 3.13 from:
    echo   https://www.python.org/downloads/
    echo.
    echo IMPORTANT: In the Python installer, make sure to check:
    echo   [x] "Add python.exe to PATH"
    echo.
    pause
    exit /b 1
)

echo [1/4] Python detected:
%PY_CMD% --version
echo.

:: 2. Check / Create Virtual Environment
if not exist "venv\Scripts\python.exe" (
    echo [2/4] Creating Python virtual environment (venv)...
    %PY_CMD% -m venv venv
    if %errorlevel% neq 0 (
        echo.
        echo [ERROR] Failed to create virtual environment.
        echo Please ensure you have write permissions in this folder.
        pause
        exit /b 1
    )
    echo Virtual environment created successfully.
) else (
    echo [2/4] Existing virtual environment found.
)

:: 3. Bootstrap pip, setuptools, and wheel (vital for Python 3.12 & 3.13)
echo.
echo [3/4] Preparing package installer (pip, setuptools, wheel)...
"venv\Scripts\python.exe" -m pip install --upgrade pip setuptools wheel --quiet
if %errorlevel% neq 0 (
    echo [NOTICE] Retrying bootstrap with standard output...
    "venv\Scripts\python.exe" -m pip install --upgrade pip setuptools wheel
)

:: 4. Install Dependencies from requirements.txt
echo.
echo [4/4] Installing dependencies from requirements.txt...
"venv\Scripts\python.exe" -m pip install -r requirements.txt --quiet
if %errorlevel% neq 0 (
    echo [WARNING] Retrying dependency installation with verbose output...
    "venv\Scripts\python.exe" -m pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo.
        echo [ERROR] Dependency installation failed!
        echo Please check the error messages above.
        pause
        exit /b 1
    )
)

echo.
echo ================================================================
echo               Launching DeskPilot...
echo ================================================================
echo.

"venv\Scripts\python.exe" main.py

if %errorlevel% neq 0 (
    echo.
    echo [NOTICE] DeskPilot closed or encountered an error.
    pause
)
