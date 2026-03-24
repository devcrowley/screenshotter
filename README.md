# Screenshotter

Screenshotter is a small Windows utility that captures your entire desktop at a set interval and saves each screenshot as a JPEG file. It was built for situations where you want a passive record of your screen activity without any complicated setup.

## Features

- Captures all active monitors as a single combined image
- Configurable interval using minutes, seconds, or both together
- Screenshots are saved to a `Screenshots` folder next to the executable, named by date and time
- Runs quietly in the system tray with a right-click menu for quick access
- Optional brief on-screen confirmation each time a screenshot is taken
- Settings are remembered between sessions

## Usage

Run `Screenshotter.exe`. A small window will appear where you can set your capture interval and preferences. Once you click Start, the app minimizes to the system tray and begins taking screenshots at the interval you specified.

Right-clicking the tray icon gives you options to start or stop the timer, reopen the window, or exit the app entirely.

## Building from Source

Requirements: Python 3.10+ and the packages listed in `requirements.txt`.

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pyinstaller --onefile --windowed --name Screenshotter screenshotter.py
```

The compiled executable will be in the `dist` folder.

## Notes

- JPEG quality is configurable from the UI (1-95). It defaults to 80 and is saved between sessions.
- The app captures whatever monitors Windows considers active at the time of the screenshot. Monitors in sleep mode may not appear depending on your driver configuration.


