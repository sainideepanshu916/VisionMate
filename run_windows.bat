@echo off
REM ================================================================
REM  VisionMate - one-click setup and start for Windows
REM  Double-click this file. It must stay inside the VisionMate folder.
REM  Phones on the same Wi-Fi can connect. For this laptop only,
REM  use run_windows_local.bat instead.
REM ================================================================
setlocal
cd /d "%~dp0"
title VisionMate

IF NOT EXIST "app.py" (
    echo ERROR: app.py was not found next to this file.
    echo Extract the WHOLE VisionMate.zip first - right-click it, Extract All -
    echo then run run_windows.bat from the extracted VisionMate folder.
    goto :fail
)
IF NOT EXIST "models\yolox_s_int8.onnx" (
    echo ERROR: the models folder is missing. Extract the WHOLE VisionMate.zip again.
    goto :fail
)

REM --- 1. Make sure a working virtual environment exists ---------------
IF EXIST ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys" >nul 2>&1
    IF ERRORLEVEL 1 (
        echo The old .venv folder does not work any more - creating a new one ...
        rmdir /s /q ".venv"
    )
)
IF NOT EXIST ".venv\Scripts\python.exe" (
    echo Creating a virtual environment in .venv - one time only ...
    py -3 -m venv .venv >nul 2>&1
)
IF NOT EXIST ".venv\Scripts\python.exe" (
    python -m venv .venv
)
IF NOT EXIST ".venv\Scripts\python.exe" (
    echo.
    echo ERROR: Python was not found, or it could not create a virtual environment.
    echo Install Python 3.12 or 3.13, 64-bit, from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during installation. Then run this file again.
    goto :fail
)

REM --- 2. Install the required packages - fast after the first time ----
echo Checking required packages. The first time this downloads about 70 MB and takes a few minutes ...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
IF ERRORLEVEL 1 (
    echo.
    echo ERROR: Installing packages failed. Check your internet connection and try again.
    echo College Wi-Fi sometimes blocks downloads - a mobile hotspot usually works.
    goto :fail
)

REM --- 3. Start - start.py checks Python, the AI models and the port ----
".venv\Scripts\python.exe" start.py %*
IF ERRORLEVEL 1 goto :fail
echo.
echo VisionMate has stopped.
pause
endlocal
exit /b 0

:fail
echo.
echo VisionMate could not start. Read the message above, fix it, then run this file again.
pause
endlocal
exit /b 1
