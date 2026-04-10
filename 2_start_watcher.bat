@echo off
:: ============================================================
:: 2_start_watcher.bat
:: Starts the Calibre watcher in a console window.
:: Close the window (or press Ctrl+C) to stop it.
:: ============================================================

:: Change to the folder where this .bat lives (so log file lands here)
cd /d "%~dp0"

echo Starting Calibre Auto-Add Watcher...
echo Press Ctrl+C or close this window to stop.
echo.

python "%~dp0calibre_watcher.py"

:: If Python exits with an error, pause so you can read the message
if errorlevel 1 (
    echo.
    echo Watcher exited with an error (see above).
    pause
)
