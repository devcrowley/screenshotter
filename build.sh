#!/usr/bin/env bash
set -e

VENV=".venv/bin"

echo "Activating virtual environment..."
source "$VENV/activate"

echo "Building Screenshotter..."
"$VENV/pyinstaller" --onefile --windowed --name Screenshotter screenshotter.py

echo
if [ -f "dist/Screenshotter" ]; then
    echo "Build complete: dist/Screenshotter"
else
    echo "Build failed. Check the output above for errors."
    exit 1
fi
