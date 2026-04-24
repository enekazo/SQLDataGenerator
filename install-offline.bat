@echo off
REM Offline Installation Script for SQLDataGenerator
REM This script installs all dependencies from the local wheels directory

echo.
echo ============================================
echo SQLDataGenerator Offline Installation
echo ============================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.10+ first
    pause
    exit /b 1
)

echo [1/3] Installing dependencies from wheels...
python -m pip install --no-index --find-links .\wheels -r requirements.txt
if %errorlevel% neq 0 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)

echo.
echo [2/3] Installing SQLDataGenerator...
python -m pip install --no-index --find-links .\wheels -e .
if %errorlevel% neq 0 (
    echo ERROR: Failed to install SQLDataGenerator
    pause
    exit /b 1
)

echo.
echo [3/3] Verifying installation...
datagen profile list >nul 2>&1
if %errorlevel% neq 0 (
    echo WARNING: datagen command not recognized yet
    echo Try restarting PowerShell or Command Prompt
    echo.
)

echo.
echo ============================================
echo Installation Complete!
echo ============================================
echo.
echo Next steps:
echo   1. Create a connection profile:
echo      datagen profile add mydb
echo.
echo   2. Extract the Oracle schema:
echo      datagen schema extract mydb
echo.
echo   3. Start the data generator:
echo      datagen start mydb
echo.
echo For detailed instructions, see OFFLINE_INSTALLATION.md
echo.
pause
