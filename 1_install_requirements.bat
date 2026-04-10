@echo off
:: ============================================================
:: 1_install_requirements.bat
:: Installs the Python dependencies needed by calibre_watcher.py
:: Run this once before using the watcher.
:: ============================================================

echo Installing Python dependencies for Calibre Watcher...
echo.

:: Check Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not on your PATH.
    echo.
    echo Download Python from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

python -m pip install --upgrade pip
python -m pip install watchdog>=4.0.0

if errorlevel 1 (
    echo.
    echo ERROR: Installation failed. See the message above.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  Dependencies installed successfully!
echo  You can now run 2_start_watcher.bat
echo ============================================================
pause
