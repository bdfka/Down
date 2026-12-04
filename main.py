from __future__ import annotations

import threading
import webview


class WindowApi:
    def __init__(self):
        self.window = None
        self._drag_origin = None
        self._lock = threading.Lock()

    def attach(self, window):
        self.window = window

    def minimize(self):
        if self.window:
            self.window.minimize()
        return True

    def toggle_maximize(self):
        if not self.window:
            return False
        if self.window.is_maximized:
            self.window.restore()
            return False
        self.window.maximize()
        return True

    def close(self):
        if self.window:
            self.window.destroy()
        return True

    def begin_drag(self, screen_x, screen_y):
        if not self.window or self.window.is_maximized:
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
    window = webview.create_window(
        "Down",
        "desktop.html",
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
    webview.start(debug=False, http_server=False)


if __name__ == "__main__":
    main()
