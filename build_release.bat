@echo off
:: ============================================================
:: build_release.bat
:: Compiles setup_wizard.py into a standalone Windows .exe
:: using PyInstaller. No Python installation required to run
:: the resulting .exe.
::
:: Output: dist\CalibreWatcher_Setup.exe
::
:: Usage:
::   1. Run this script once to produce the .exe
::   2. On GitHub: go to Releases → Draft a new release
::      → attach dist\CalibreWatcher_Setup.exe as a release asset
::   3. Users can download and run the .exe directly —
::      no Python needed just for the setup wizard
::
:: Note: calibre_watcher.py itself still requires Python to run.
:: Users will need Python installed to use the watcher after setup.
:: ============================================================

cd /d "%~dp0"

echo Installing PyInstaller...
python -m pip install pyinstaller
if errorlevel 1 (
    echo.
    echo ERROR: Could not install PyInstaller.
    pause
    exit /b 1
)

echo.
echo Building CalibreWatcher_Setup.exe ...
echo.

pyinstaller ^
    --onefile ^
    --windowed ^
    --name "CalibreWatcher_Setup" ^
    --add-data "requirements.txt;." ^
    setup_wizard.py

:: --onefile    : single .exe, no extra folder needed
:: --windowed   : no console window (GUI mode only in compiled .exe)
:: --add-data   : bundles requirements.txt so pip install still works

if errorlevel 1 (
    echo.
    echo Build failed. See output above.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  Build successful!
echo  Output: dist\CalibreWatcher_Setup.exe
echo.
echo  To publish a GitHub release:
echo    1. Go to your repo on github.com
echo    2. Click "Releases" on the right side
echo    3. Click "Draft a new release"
echo    4. Set a version tag (e.g. v1.0.0)
echo    5. Drag dist\CalibreWatcher_Setup.exe into the
echo       "Attach binaries" area
echo    6. Click "Publish release"
echo ============================================================
pause
