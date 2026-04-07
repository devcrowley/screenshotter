import tkinter as tk
from tkinter import ttk
import threading
import time
import json
import os
import sys
from datetime import datetime

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat
import mss
import pystray


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

def get_base_dir() -> str:
    """Return the folder that contains the running .exe (frozen) or script."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = get_base_dir()
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
SCREENSHOTS_DIR = os.path.join(BASE_DIR, "Screenshots")

DEFAULT_CONFIG: dict = {
    "minutes": "",
    "seconds": "30",
    "jpeg_quality": "80",
    "visual_confirmation": True,
    "skip_duplicates": False,
    "open_on_startup": True,
}

# Downscale factor and mean-pixel-difference threshold used for duplicate detection.
# At 10% scale a blinking cursor produces a mean diff well below 0.1;
# meaningful content changes (text edits, page scrolls) produce values above 1.0.
_COMPARISON_SCALE: float = 0.1
_DIFF_THRESHOLD: float = 1.0


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------

def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            # Fill in any keys added in later versions
            for key, val in DEFAULT_CONFIG.items():
                data.setdefault(key, val)
            return data
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()


def save_config(cfg: dict) -> None:
    with open(CONFIG_FILE, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2)


# ---------------------------------------------------------------------------
# Tray icon image  (64×64 dark square with an "S")
# ---------------------------------------------------------------------------

def make_tray_icon() -> Image.Image:
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Background square
    draw.rectangle([1, 1, size - 2, size - 2], fill=(40, 40, 40), outline=(180, 180, 180), width=2)

    # "S" centred inside the square
    try:
        font = ImageFont.truetype("arial.ttf", 40)
    except OSError:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), "S", font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = (size - text_w) // 2 - bbox[0]
    y = (size - text_h) // 2 - bbox[1]
    draw.text((x, y), "S", fill=(220, 220, 220), font=font)

    return img


# ---------------------------------------------------------------------------
# Screenshot helpers
# ---------------------------------------------------------------------------

def _capture_image() -> Image.Image:
    """Capture all monitors and return a PIL Image (not yet saved)."""
    with mss.mss() as sct:
        monitor = sct.monitors[0]
        raw = sct.grab(monitor)
        return Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")


def _save_screenshot(img: Image.Image, quality: int = 80) -> str:
    """Save a captured PIL Image as a JPEG and return the timestamp string."""
    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = os.path.join(SCREENSHOTS_DIR, f"{timestamp}.jpg")
    img.save(filename, "JPEG", quality=quality)
    return timestamp


def _is_significantly_different(img_a: Image.Image, img_b: Image.Image) -> bool:
    """Return True if the two images differ enough to be worth saving."""
    w, h = img_a.size
    small_w = max(1, int(w * _COMPARISON_SCALE))
    small_h = max(1, int(h * _COMPARISON_SCALE))
    a = img_a.resize((small_w, small_h), Image.Resampling.LANCZOS)
    b = img_b.resize((small_w, small_h), Image.Resampling.LANCZOS)
    diff = ImageChops.difference(a, b)
    stat = ImageStat.Stat(diff)
    mean_diff = sum(stat.mean) / len(stat.mean)
    return mean_diff >= _DIFF_THRESHOLD


# ---------------------------------------------------------------------------
# Main application
# ---------------------------------------------------------------------------

class ScreenshotterApp:

    def __init__(self) -> None:
        self.config = load_config()
        self.running = False
        self._stop_event = threading.Event()
        self._prev_image: Image.Image | None = None

        # Build the main Tkinter window
        self.root = tk.Tk()
        self.root.title("Screenshotter")
        self.root.resizable(False, False)
        # Closing the window hides it; use tray → Exit to quit fully
        self.root.protocol("WM_DELETE_WINDOW", self._hide_window)

        self._build_ui()

        # Start the system-tray icon in a daemon thread
        self.tray_icon: pystray.Icon | None = None
        tray_thread = threading.Thread(target=self._run_tray, daemon=True)
        tray_thread.start()

        # Honour the "open on startup" preference
        if not self.config.get("open_on_startup", True):
            self.root.withdraw()

        self.root.mainloop()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        pad = {"padx": 8, "pady": 4}
        frame = ttk.Frame(self.root, padding=16)
        frame.grid(row=0, column=0, sticky="nsew")

        # ── Interval inputs ──────────────────────────────────────────
        ttk.Label(frame, text="Minutes between screenshots:").grid(
            row=0, column=0, sticky="w", **pad
        )
        self.minutes_var = tk.StringVar(value=self.config.get("minutes", ""))
        ttk.Entry(frame, textvariable=self.minutes_var, width=10).grid(
            row=0, column=1, sticky="w", **pad
        )

        ttk.Label(frame, text="Seconds between screenshots:").grid(
            row=1, column=0, sticky="w", **pad
        )
        self.seconds_var = tk.StringVar(value=self.config.get("seconds", ""))
        ttk.Entry(frame, textvariable=self.seconds_var, width=10).grid(
            row=1, column=1, sticky="w", **pad
        )

        # ── JPEG quality ─────────────────────────────────────────────
        ttk.Label(frame, text="JPEG quality (1-95):").grid(
            row=2, column=0, sticky="w", **pad
        )
        self.quality_var = tk.StringVar(value=self.config.get("jpeg_quality", "80"))
        ttk.Entry(frame, textvariable=self.quality_var, width=10).grid(
            row=2, column=1, sticky="w", **pad
        )

        # ── Options ──────────────────────────────────────────────────
        self.visual_var = tk.BooleanVar(value=self.config.get("visual_confirmation", True))
        ttk.Checkbutton(
            frame,
            text="Visual confirmation of screenshot",
            variable=self.visual_var,
        ).grid(row=3, column=0, columnspan=2, sticky="w", **pad)

        self.skip_dupes_var = tk.BooleanVar(value=self.config.get("skip_duplicates", False))
        ttk.Checkbutton(
            frame,
            text="Skip duplicate screenshots",
            variable=self.skip_dupes_var,
        ).grid(row=4, column=0, columnspan=2, sticky="w", **pad)

        # ── Start / Pause button ─────────────────────────────────────
        self.start_btn = ttk.Button(frame, text="Start", width=18, command=self._toggle_running)
        self.start_btn.grid(row=5, column=0, columnspan=2, pady=(8, 4))

        # ── Status label ─────────────────────────────────────────────
        self.status_var = tk.StringVar(value="Stopped")
        ttk.Label(frame, textvariable=self.status_var, foreground="gray").grid(
            row=6, column=0, columnspan=2, pady=(0, 6)
        )

        # ── Separator ────────────────────────────────────────────────
        ttk.Separator(frame, orient="horizontal").grid(
            row=7, column=0, columnspan=2, sticky="ew", pady=6
        )

        # ── Startup checkbox ─────────────────────────────────────────
        self.startup_var = tk.BooleanVar(value=self.config.get("open_on_startup", True))
        ttk.Checkbutton(
            frame,
            text="Open window on startup",
            variable=self.startup_var,
        ).grid(row=8, column=0, columnspan=2, sticky="w", **pad)

        # ── Save Settings button ─────────────────────────────────────
        ttk.Button(frame, text="Save Settings", width=18, command=self._save_settings).grid(
            row=9, column=0, columnspan=2, pady=(6, 2)
        )

        # ── View Screenshots button ──────────────────────────────────
        ttk.Button(frame, text="View Screenshots", width=18, command=self._open_screenshots_folder).grid(
            row=10, column=0, columnspan=2, pady=(2, 0)
        )

    # ------------------------------------------------------------------
    # Interval helpers
    # ------------------------------------------------------------------

    def _get_interval(self) -> int:
        """Return total interval in seconds (minutes + seconds, additive)."""
        total = 0
        try:
            total += int(self.minutes_var.get().strip()) * 60
        except (ValueError, TypeError):
            pass
        try:
            total += int(self.seconds_var.get().strip())
        except (ValueError, TypeError):
            pass
        return total

    # ------------------------------------------------------------------
    # Start / Stop / Toggle
    # ------------------------------------------------------------------

    def _toggle_running(self) -> None:
        if self.running:
            self._stop_timer()
        else:
            self._start_timer()

    def _start_timer(self) -> None:
        interval = self._get_interval()
        if interval <= 0:
            self.status_var.set("Set at least 1 second before starting.")
            return
        self.running = True
        self._stop_event.clear()
        self.start_btn.config(text="Pause")
        self._set_status(f"Running — every {interval}s")
        threading.Thread(target=self._screenshot_loop, daemon=True).start()
        if self.tray_icon is not None:
            self.tray_icon.update_menu()

    def _stop_timer(self) -> None:
        self.running = False
        self._stop_event.set()
        self._prev_image = None  # reset so the next session starts fresh
        self.start_btn.config(text="Start")
        self._set_status("Stopped")
        if self.tray_icon is not None:
            self.tray_icon.update_menu()

    def _set_status(self, msg: str) -> None:
        self.status_var.set(msg)

    # ------------------------------------------------------------------
    # Screenshot loop  (runs in background thread)
    # ------------------------------------------------------------------

    def _screenshot_loop(self) -> None:
        while not self._stop_event.is_set():
            interval = self._get_interval()
            # Sleep in 100 ms chunks so Stop responds quickly
            elapsed = 0
            while elapsed < interval and not self._stop_event.is_set():
                time.sleep(0.1)
                elapsed += 0.1

            if self._stop_event.is_set():
                return

            try:
                quality = max(1, min(95, int(self.quality_var.get().strip())))
            except (ValueError, TypeError):
                quality = 80

            img = _capture_image()

            if self.skip_dupes_var.get() and self._prev_image is not None:
                if not _is_significantly_different(img, self._prev_image):
                    self._prev_image = img
                    continue  # nothing meaningful changed; skip saving

            self._prev_image = img
            timestamp = _save_screenshot(img, quality)

            if self.visual_var.get():
                # Must touch Tkinter widgets from the main thread
                self.root.after(0, lambda ts=timestamp: self._show_toast(ts))

    # ------------------------------------------------------------------
    # Manual screenshot (tray "Take Screenshot Now")
    # ------------------------------------------------------------------

    def _manual_screenshot(self) -> None:
        try:
            quality = max(1, min(95, int(self.quality_var.get().strip())))
        except (ValueError, TypeError):
            quality = 80
        img = _capture_image()
        timestamp = _save_screenshot(img, quality)
        if self.visual_var.get():
            self.root.after(0, lambda ts=timestamp: self._show_toast(ts))

    # ------------------------------------------------------------------
    # Toast notification
    # ------------------------------------------------------------------

    def _show_toast(self, timestamp: str) -> None:
        toast = tk.Toplevel(self.root)
        toast.overrideredirect(True)
        toast.attributes("-topmost", True)
        toast.attributes("-alpha", 0.88)

        lbl = tk.Label(
            toast,
            text=f"Screenshot Taken: {timestamp}",
            bg="#eeff00",
            fg="#830000",
            font=("Segoe UI", 20),
            padx=14,
            pady=8,
        )
        lbl.pack()

        # Position: bottom-right of the primary monitor, above the taskbar
        toast.update_idletasks()
        w = toast.winfo_reqwidth()
        h = toast.winfo_reqheight()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = sw - w - 20
        y = sh - h - 56       # 56 px clears a standard taskbar height
        toast.geometry(f"+{x}+{y}")

        toast.after(2000, toast.destroy)

    # ------------------------------------------------------------------
    # Settings persistence
    # ------------------------------------------------------------------

    def _open_screenshots_folder(self) -> None:
        os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(SCREENSHOTS_DIR)
        else:
            import subprocess
            subprocess.Popen(["xdg-open", SCREENSHOTS_DIR])

    def _save_settings(self) -> None:
        self.config["minutes"] = self.minutes_var.get().strip()
        self.config["seconds"] = self.seconds_var.get().strip()
        self.config["jpeg_quality"] = self.quality_var.get().strip()
        self.config["visual_confirmation"] = self.visual_var.get()
        self.config["skip_duplicates"] = self.skip_dupes_var.get()
        self.config["open_on_startup"] = self.startup_var.get()
        save_config(self.config)
        self.status_var.set("Settings saved.")
        # Restore the status label after 2 s
        self.root.after(
            2000,
            lambda: self._set_status("Running — every " + str(self._get_interval()) + "s"
                                      if self.running else "Stopped"),
        )

    # ------------------------------------------------------------------
    # Window visibility
    # ------------------------------------------------------------------

    def _hide_window(self) -> None:
        self.root.withdraw()

    def _show_window(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    # ------------------------------------------------------------------
    # System tray  (runs in daemon thread)
    # ------------------------------------------------------------------

    def _run_tray(self) -> None:
        icon_image = make_tray_icon()

        def on_start_stop(icon, item) -> None:          # noqa: ARG001
            if self.running:
                self.root.after(0, self._stop_timer)
            else:
                self.root.after(0, self._start_timer)

        def on_screenshot_now(icon, item) -> None:      # noqa: ARG001
            threading.Timer(0.5, self._manual_screenshot).start()

        def on_open(icon, item) -> None:                # noqa: ARG001
            self.root.after(0, self._show_window)

        def on_exit(icon, item) -> None:                # noqa: ARG001
            self.root.after(0, self._exit_app)

        menu = pystray.Menu(
            pystray.MenuItem(
                lambda item: "Stop" if self.running else "Start",  # dynamic label
                on_start_stop,
            ),
            pystray.MenuItem("Take Screenshot Now", on_screenshot_now),
            pystray.MenuItem("Open UI", on_open),
            pystray.MenuItem("Exit", on_exit),
        )

        self.tray_icon = pystray.Icon("Screenshotter", icon_image, "Screenshotter", menu)
        self.tray_icon.run()

    # ------------------------------------------------------------------
    # Full exit
    # ------------------------------------------------------------------

    def _exit_app(self) -> None:
        self._stop_timer()
        if self.tray_icon is not None:
            self.tray_icon.stop()
        self.root.destroy()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    ScreenshotterApp()
