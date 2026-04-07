# Screenshotter

Screenshotter is a small desktop utility that captures your entire desktop at a set interval and saves each screenshot as a JPEG file. It was built for situations where you want a passive record of your screen activity without any complicated setup. It runs on Windows and Linux.

## Features

- Captures all active monitors as a single combined image
- Configurable interval using minutes, seconds, or both together
- Screenshots are saved to a `Screenshots` folder next to the executable, named by date and time
- Runs quietly in the system tray with a right-click menu for quick access
- Optional brief on-screen confirmation each time a screenshot is taken
- Optional duplicate skipping — if nothing meaningful has changed on screen since the last screenshot, the capture is discarded
- Settings are remembered between sessions

## Usage

After starting the app, a small window will appear where you can set your capture interval and preferences. Once you click Start, the app minimizes to the system tray and begins taking screenshots at the interval you specified.

Right-clicking the tray icon gives you options to start or stop the timer, reopen the window, or exit the app entirely.

## Building from Source

Requirements: Python 3.10+ and the packages listed in `requirements.txt`.

The easiest way to build is to use the included scripts after setting up your virtual environment and installing dependencies:

**Windows**
```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
build.bat
```

**Linux**
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
chmod +x build.sh && ./build.sh
```

The compiled executable will be in the `dist` folder.

## Linux Compatibility

The app runs on Linux with a few things worth knowing:

- **System tray:** Works out of the box on KDE, XFCE, MATE, and Cinnamon. On GNOME (the default desktop on Ubuntu 22.04+ and Fedora), the tray icon requires the `gnome-shell-extension-appindicator` extension to be installed and enabled. Without it, the tray icon will not appear, though the app will still run.
- **Opening the Screenshots folder:** Uses `xdg-open`, which is part of `xdg-utils`. This is pre-installed on most desktop-oriented distros but may be missing on minimal installs.
- **Binary portability:** PyInstaller links against the system's glibc. If you want the binary to run on older distros, build on the oldest system you intend to support. A binary built on Ubuntu 20.04 will run on most current distros; one built on Ubuntu 24.04 may not run on older RHEL or Debian-based systems.

## Notes

- JPEG quality is configurable from the UI (1-95). It defaults to 80 and is saved between sessions.
- The "Skip duplicate screenshots" option compares each capture to the previous one before saving. It downscales both images to 10% of their original size and measures the average pixel difference. Minor changes like a blinking cursor or a clock update are ignored; visible content changes like document edits, page scrolls, or new windows will trigger a save. Manual screenshots taken from the tray menu always save regardless of this setting.
- The app captures whatever monitors the OS considers active at the time of the screenshot. Monitors in sleep mode may not appear depending on your driver configuration.


