@echo off
rem Builds dist\Changgwi.exe (needs the .venv with requirements-build.txt).
cd /d "%~dp0"
".venv\Scripts\python" -m pip install -r requirements-build.txt || exit /b 1
".venv\Scripts\python" -m PyInstaller --noconfirm --clean changgwi.spec || exit /b 1
echo.
echo Built dist\Changgwi.exe
