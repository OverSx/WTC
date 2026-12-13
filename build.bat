@echo off
setlocal
cd /d "%~dp0"
set "WTC_PYTHON=%~dp0.qtcreator\Python_3_14_0venv\Scripts\python.exe"
if not exist "%WTC_PYTHON%" set "WTC_PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%WTC_PYTHON%" (
    echo Python environment not found. Create .venv and install requirements.txt first.
    pause
    exit /b 1
)
"%WTC_PYTHON%" -m pip install -r requirements-build.txt
if errorlevel 1 goto failed
"%WTC_PYTHON%" -m PyInstaller --noconfirm WTC.spec
if errorlevel 1 goto failed
echo.
echo Ready: %~dp0dist\WTC\WTC.exe
echo Keep the entire dist\WTC folder together.
pause
exit /b 0
:failed
echo Build failed. See the error above.
pause
exit /b 1
