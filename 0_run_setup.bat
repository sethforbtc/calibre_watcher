@echo off
:: ============================================================
:: 0_run_setup.bat
:: Launches the Calibre Watcher setup wizard.
:: Run this first after cloning or downloading the project.
:: ============================================================

cd /d "%~dp0"

:: Check Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo  ERROR: Python is not installed or not on your PATH.
    echo.
    echo  Download Python from https://www.python.org/downloads/
    echo  During installation, check "Add Python to PATH".
    echo.
    pause
    exit /b 1
)

:: Launch GUI wizard (pass --cli for terminal mode)
python "%~dp0setup_wizard.py" %*
