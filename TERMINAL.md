# Running Friday from the terminal

Every way to run this project from a terminal, verified against the code.
Windows examples below; on macOS/Linux the commands are the same except
`py` -> `python3` and activation is `source .venv/bin/activate`.

## 0. Get into the project folder

```bat
cd C:\path\to\floating-agent-python
py --version
```

(Python 3.11–3.14 is ideal; 3.15 works — the voice stack auto-switches
to sherpa-onnx. If `py` isn't found, use `python` everywhere below.)

## 1. One-time setup — recommended: a virtual environment

```bat
py -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

PowerShell refused to activate with "running scripts is disabled"? Either
run once:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

or just use `cmd` instead of PowerShell.

Then Friday's voice (one-time model download, ~300 MB):

```bat
python setup_kokoro_voice.py --no-play
```

## 2. Run Friday (the floating circle — the whole assistant)

```bat
python agent_overlay.py
```

That's the main app: wake word listening, the circle, all panels, the
clock/alarms. Stop it with Ctrl+C in the terminal or right-click the
circle -> Quit.

Shortcut without a venv: `RUN_FRIDAY.bat` (installs deps + voice, then
launches) — from a terminal just type `RUN_FRIDAY.bat`.

## 3. Run the individual panels standalone

Each works on its own, no floating circle needed:

```bat
python -m settings_panel            REM Settings (opens on Profile)
python -m settings_panel keys       REM Settings, straight to Keys & Connect
python -m friday_chat               REM Chat panel (uses your Settings models)
python -m friday_chat --demo        REM Chat with a local sample responder -- no API keys needed
python -m todo_panel                REM To-do kanban
python -m friday_browser            REM Browser panel (optionally: friday_browser https://example.com)
python launch_ide.py                REM the IDE, no voice/API stack needed
python launch_ide.py C:\path\to\project    REM IDE opening a real folder
```

`launch_ide.py` only needs the IDE subset, so a bare machine can run it
with: `python -m pip install -r requirements-ide.txt`.

## 4. Diagnostic tools

```bat
python tools\check_qt_install.py    REM is Qt/QML able to run here?
python tools\diagnose_mic.py        REM microphone + speech stack check
python tools\list_voices.py         REM what TTS voices the OS offers
```

## 5. Tests (optional, but nice)

Headless-safe suites (no display needed):

```bat
python dev_tests\test_settings_panel.py
python dev_tests\test_friday_memory.py
```

GUI suites want a desktop session — on Windows just run them normally:

```bat
python dev_tests\test_panel_clock.py
```

## Troubleshooting

- **`ModuleNotFoundError: No module named 'PySide6'`** — you're not in
  the venv, or the install didn't finish: repeat step 1.
- **Qt plugin / `libxkbcommon` / platform errors on Linux** —
  `sudo apt install libxcb-cursor0 libxkbcommon-x11-0` (full list in
  requirements.txt's comments). Windows doesn't need this.
- **Mic never hears the wake word** — `python tools\diagnose_mic.py`.
- **No voice after install** — `python setup_kokoro_voice.py --check`
  tells you exactly what's missing.
- Everything is stored encrypted under Friday's memory folder; see
  SECURITY.md for what that means.
