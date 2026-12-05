from __future__ import annotations

import sys
import threading
import os
from pathlib import Path
import webview


class WindowApi:
    def __init__(self):
        self.window = None
        self._drag_origin = None
        self._lock = threading.Lock()
        self._maximized = False

    def attach(self, window):
        self.window = window

    def minimize(self):
        if self.window:
            self.window.minimize()
        return True

    def toggle_maximize(self):
        if not self.window:
            return False
        if self._maximized:
            self.window.restore()
            self._maximized = False
            return False
        self.window.maximize()
        self._maximized = True
        return True

    def close(self):
        if self.window:
            self.window.destroy()
        return True

    def begin_drag(self, screen_x, screen_y):
        if not self.window or self._maximized:
            return False
        with self._lock:
            self._drag_origin = (int(screen_x), int(screen_y), *self.window.get_position())
        return True

    def move_drag(self, screen_x, screen_y):
        with self._lock:
            origin = self._drag_origin
        if not self.window or not origin:
            return False
        sx, sy, wx, wy = origin
        self.window.move(wx + int(screen_x) - sx, wy + int(screen_y) - sy)
        return True

    def end_drag(self):
        with self._lock:
            self._drag_origin = None
        return True


def main():
    api = WindowApi()
    base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    shell_path = base_dir / "desktop.html"
    window = webview.create_window(
        "Werw",
        str(shell_path),
        width=1440,
        height=900,
        min_size=(760, 520),
        frameless=True,
        easy_drag=False,
        js_api=api,
        background_color="#090b12",
        text_select=True,
    )
    api.attach(window)
    # Persist Supabase auth cookies and messenger localStorage (theme/settings).
    app_data = Path(os.environ.get('LOCALAPPDATA') or os.environ.get('APPDATA') or Path.home())
    storage_dir = app_data / 'Werw' / 'WebView'
    storage_dir.mkdir(parents=True, exist_ok=True)
    webview.start(debug=False, http_server=False, private_mode=False, storage_path=str(storage_dir))


if __name__ == "__main__":
    main()
