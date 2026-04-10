@echo off
:: ============================================================
:: 2b_start_watcher_silent.bat
:: Starts the watcher with NO console window.
:: The watcher runs in the background — check calibre_watcher.log
:: to see what it's doing.
::
:: To stop it: open Task Manager → Details tab → find pythonw.exe
:: → right-click → End task
:: ============================================================

cd /d "%~dp0"

:: Find pythonw.exe alongside the regular python.exe
for /f "delims=" %%i in ('where python 2^>nul') do (
    set "PYTHONW=%%i"
    goto :found
)

echo Python not found on PATH.
pause
exit /b 1

:found
:: Replace python.exe with pythonw.exe (same folder, no console window)
set "PYTHONW=%PYTHONW:python.exe=pythonw.exe%"

if not exist "%PYTHONW%" (
    echo pythonw.exe not found at %PYTHONW%
    echo Falling back to python.exe ^(console window will appear^)
    set "PYTHONW=%PYTHONW:pythonw.exe=python.exe%"
)

start "" "%PYTHONW%" "%~dp0calibre_watcher.py"

echo Watcher started silently.
echo Check calibre_watcher.log to see activity.
echo To stop it: Task Manager ^> Details tab ^> pythonw.exe ^> End task
timeout /t 3 >nul
