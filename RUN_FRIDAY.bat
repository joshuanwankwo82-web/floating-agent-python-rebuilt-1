@echo off
:: Friday -- one-click launcher for Windows.
:: 1) Installs the Python packages Friday needs (skips instantly if ready).
:: 2) Downloads Friday's Kokoro voice the first time (setup_kokoro_voice.py).
:: 3) Starts the floating circle (agent_overlay.py).
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo   [MISSING] Python is not installed or not on PATH.
    echo   Get it from https://www.python.org/downloads/
    echo   IMPORTANT: tick "Add python.exe to PATH" during setup.
    echo.
    pause
    exit /b 1
)
echo Installing/checking dependencies (one-time startup, ~1-2 min first run)...
rem requirements.txt is the single source of truth for dependencies --
rem don't maintain a second hardcoded list here.
python -m pip install --quiet -r requirements.txt
if errorlevel 1 (
    echo.
    echo   [INFO] Some optional voice packages may have failed -- e.g.
    echo   PyAudio/PyAudioWPatch need a compiler on Windows. Friday still
    echo   runs without them.
    echo.
)
set FRIDAY_VOICE_OK=1
:: ready = kokoro-onnx (Python <= 3.14) or sherpa-onnx (3.15+) plus its model
python setup_kokoro_voice.py --check >nul 2>nul
if errorlevel 1 set FRIDAY_VOICE_OK=0
if "%FRIDAY_VOICE_OK%"=="0" (
    echo.
    echo Setting up Friday's voice: Kokoro, bm_daniel -- one time only...
    python setup_kokoro_voice.py --no-play
)
echo.
echo Starting Friday...
python agent_overlay.py
exit /b 0
