@echo off
:: ============================================================
:: 4_uninstall_startup_task.bat
:: Removes the CalibreAutoAddWatcher startup task.
:: Run as Administrator.
:: ============================================================

set "TASK_NAME=CalibreAutoAddWatcher"

echo Removing scheduled task: %TASK_NAME% ...
schtasks /delete /tn "%TASK_NAME%" /f

if errorlevel 1 (
    echo.
    echo Could not remove the task (it may not exist, or you need to run as Administrator).
) else (
    echo Done. The watcher will no longer start automatically at login.
)
pause
