@echo off
setlocal

set VENV=.venv\Scripts

echo Activating virtual environment...
call %VENV%\activate.bat

echo Building Screenshotter.exe...
%VENV%\pyinstaller --onefile --windowed --name Screenshotter screenshotter.py

echo.
if exist dist\Screenshotter.exe (
    echo Build complete: dist\Screenshotter.exe
) else (
    echo Build failed. Check the output above for errors.
    exit /b 1
)

endlocal
