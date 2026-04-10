@echo off
:: ============================================================
:: 3_install_startup_task.bat
:: Registers calibre_watcher.py as a Windows Task Scheduler task
:: that starts automatically when you log in.
::
:: Run this script as Administrator (right-click → Run as administrator).
:: ============================================================

:: Resolve the full path to this folder and the Python script
set "SCRIPT_DIR=%~dp0"
set "SCRIPT_PATH=%SCRIPT_DIR%calibre_watcher.py"
set "TASK_NAME=CalibreAutoAddWatcher"

echo ============================================================
echo  Registering Calibre Auto-Add Watcher as a startup task
echo ============================================================
echo.
echo Script : %SCRIPT_PATH%
echo Task   : %TASK_NAME%
echo.

:: Find the python.exe on PATH
for /f "delims=" %%i in ('where python 2^>nul') do (
    set "PYTHON_EXE=%%i"
    goto :found_python
)
echo ERROR: Python not found on PATH.
echo Install Python and make sure "Add Python to PATH" is checked.
pause
exit /b 1

:found_python
echo Python : %PYTHON_EXE%
echo.

:: Delete existing task with the same name (ignore errors)
schtasks /delete /tn "%TASK_NAME%" /f >nul 2>&1

:: Create the task:
::   - Trigger: at logon of current user
::   - Action:  pythonw.exe (no console window) running calibre_watcher.py
::   - Start in the script's own folder so the log file lands there
::
:: We use pythonw.exe (if available) to avoid a console window at startup.
:: If pythonw.exe isn't found we fall back to python.exe.

set "PYTHONW_EXE=%PYTHON_EXE:python.exe=pythonw.exe%"
if not exist "%PYTHONW_EXE%" set "PYTHONW_EXE=%PYTHON_EXE%"

schtasks /create ^
    /tn "%TASK_NAME%" ^
    /tr "\"%PYTHONW_EXE%\" \"%SCRIPT_PATH%\"" ^
    /sc ONLOGON ^
    /delay 0001:00 ^
    /rl HIGHEST ^
    /f

if errorlevel 1 (
    echo.
    echo ERROR: Could not create the scheduled task.
    echo Make sure you ran this script as Administrator.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  Task "%TASK_NAME%" created successfully.
echo  The watcher will start automatically the next time you log in.
echo.
echo  To start it right now without rebooting, run:
echo    2_start_watcher.bat
echo.
echo  To remove the startup task later, run:
echo    4_uninstall_startup_task.bat
echo ============================================================
pause
