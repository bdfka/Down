from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

import webview


RELEASES_FEED = "https://github.com/bdfka/Down/releases.atom"
ARCHIVE_NAME = "Down-Windows-WebView-Portable.zip"
MAX_ARCHIVE_BYTES = 500 * 1024 * 1024

# Keep the native pywebview window outside the object exposed to JavaScript.
_window = None


class WindowApi:
    def __init__(self):
        self._drag_origin = None
        self._lock = threading.Lock()
        self._maximized = False
        self._restore_geometry = None
        self._held_modifiers = set()

    def minimize(self):
        if _window is not None:
            _window.minimize()
        return True

    def toggle_maximize(self):
        if _window is None:
            return False
        if self._maximized:
            if self._restore_geometry:
                x, y, width, height = self._restore_geometry
                _window.resize(width, height)
                _window.move(x, y)
            else:
                _window.restore()
            self._maximized = False
            return False
        self._restore_geometry = (*_window.get_position(), *_window.get_size())
        if sys.platform == "win32":
            from ctypes import wintypes
            class RECT(ctypes.Structure):
                _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG), ("right", wintypes.LONG), ("bottom", wintypes.LONG)]
            class MONITORINFO(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT), ("rcWork", RECT), ("dwFlags", wintypes.DWORD)]
            user32 = ctypes.windll.user32
            monitor = user32.MonitorFromWindow(user32.GetForegroundWindow(), 2)
            info = MONITORINFO()
            info.cbSize = ctypes.sizeof(MONITORINFO)
            if monitor and user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
                work = info.rcWork
                _window.move(work.left, work.top)
                _window.resize(work.right - work.left, work.bottom - work.top)
            else:
                _window.maximize()
        else:
            _window.maximize()
        self._maximized = True
        return True

    def close(self):
        if _window is not None:
            _window.destroy()
        return True

    _KEYS = {"ESC": 0x1B, "TAB": 0x09, "ENTER": 0x0D, "BACKSPACE": 0x08,
             "UP": 0x26, "DOWN": 0x28, "LEFT": 0x25, "RIGHT": 0x27,
             "CTRL": 0x11, "ALT": 0x12, "SHIFT": 0x10}

    def _focus_messenger(self):
        try:
            if _window is not None:
                _window.evaluate_js("document.getElementById('messengerFrame')?.contentWindow?.focus()")
        except Exception:
            pass

    def toggle_shift(self):
        self._focus_messenger()
        return self._toggle_modifier("SHIFT")

    def _toggle_modifier(self, name):
        if sys.platform != "win32":
            return False
        vk = self._KEYS[name]
        user32 = ctypes.windll.user32
        if name in self._held_modifiers:
            user32.keybd_event(vk, 0, 0x0002, 0)
            self._held_modifiers.remove(name)
            return False
        user32.keybd_event(vk, 0, 0, 0)
        self._held_modifiers.add(name)
        return True

    def press_key(self, name):
        name = str(name).upper()
        self._focus_messenger()
        if name in ("CTRL", "ALT", "SHIFT"):
            return self._toggle_modifier(name)
        if sys.platform != "win32" or name not in self._KEYS:
            return False
        vk = self._KEYS[name]
        user32 = ctypes.windll.user32
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, 0x0002, 0)
        return True

    def begin_drag(self, screen_x, screen_y):
        if _window is None or self._maximized:
            return False
        with self._lock:
            self._drag_origin = (int(screen_x), int(screen_y), *_window.get_position())
        return True

    def move_drag(self, screen_x, screen_y):
        with self._lock:
            origin = self._drag_origin
        if _window is None or not origin:
            return False
        sx, sy, wx, wy = origin
        _window.move(wx + int(screen_x) - sx, wy + int(screen_y) - sy)
        return True

    def end_drag(self):
        with self._lock:
            self._drag_origin = None
        return True

    @staticmethod
    def _latest_release():
        # A tiny manifest on raw.githubusercontent.com avoids anonymous GitHub API/feed limits.
        manifest_url = "https://raw.githubusercontent.com/bdfka/Down/main/portable/latest.json"
        request = urllib.request.Request(
            manifest_url,
            headers={"Accept": "application/json", "User-Agent": "JustUs-Portable-Updater"},
        )
        with urllib.request.urlopen(request, timeout=15) as response:
            manifest = json.loads(response.read().decode("utf-8"))
        tag = manifest.get("tag_name", "")
        asset_url = manifest.get("download_url", "")
        if not (isinstance(tag, str) and tag.startswith("portable-") and tag[9:].isdigit()):
            raise ValueError("Некорректная версия в манифесте обновлений")
        expected_url = f"https://github.com/bdfka/Down/releases/download/{tag}/{ARCHIVE_NAME}"
        if asset_url != expected_url:
            raise ValueError("Некорректная ссылка на архив обновления")
        return {"tag_name": tag}, {"browser_download_url": asset_url}

    def check_update(self, current_version):
        try:
            release, asset = self._latest_release()
            if not release:
                return {"update_available": False, "latest_version": "Выпусков пока нет"}
            latest = release["tag_name"]
            current_num = int(current_version[9:]) if isinstance(current_version, str) and current_version.startswith("portable-") and current_version[9:].isdigit() else -1
            latest_num = int(latest[9:])
            return {
                "update_available": latest_num > current_num,
                "latest_version": latest,
                "download_url": asset["browser_download_url"],
            }
        except Exception as exc:
            return {"update_available": False, "error": str(exc)}

    def install_update(self, download_url, version):
        try:
            if not isinstance(download_url, str) or not download_url.startswith("https://github.com/"):
                return {"scheduled": False, "error": "Недопустимый адрес архива"}
            if not isinstance(version, str) or not version.startswith("portable-") or not version[9:].isdigit():
                return {"scheduled": False, "error": "Некорректная версия"}
            install_dir = Path(sys.executable).resolve().parent
            if not (install_dir / "JustUs.exe").is_file():
                return {"scheduled": False, "error": "Не найден JustUs.exe. Распакуй Portable в отдельную папку и запусти приложение оттуда."}

            data_dir = Path(os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or Path.home()) / "Werw" / "updates"
            data_dir.mkdir(parents=True, exist_ok=True)
            work_dir = Path(tempfile.mkdtemp(prefix="werw-update-", dir=str(data_dir)))
            archive_path = work_dir / "update.zip"
            request = urllib.request.Request(download_url, headers={"User-Agent": "JustUs-Portable-Updater"})
            with urllib.request.urlopen(request, timeout=90) as response, archive_path.open("wb") as out:
                total = 0
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_ARCHIVE_BYTES:
                        raise ValueError("Архив превышает допустимый размер")
                    out.write(chunk)

            stage_dir = work_dir / "staged"
            stage_dir.mkdir()
            extracted_bytes = [0]

            def safe_extract(zip_path, destination):
                destination.mkdir(parents=True, exist_ok=True)
                with zipfile.ZipFile(zip_path) as archive:
                    for item in archive.infolist():
                        name = item.filename.replace("\\\\", "/")
                        relative = PurePosixPath(name)
                        if relative.is_absolute() or ".." in relative.parts or (relative.parts and ":" in relative.parts[0]):
                            raise ValueError("В архиве обнаружен небезопасный путь")
                        # Do not extract links or special filesystem entries.
                        mode = (item.external_attr >> 16) & 0xFFFF
                        if mode and (mode & 0o170000) not in (0, 0o100000, 0o040000):
                            raise ValueError("В архиве обнаружен неподдерживаемый тип файла")
                        target = destination.joinpath(*relative.parts)
                        if item.is_dir():
                            target.mkdir(parents=True, exist_ok=True)
                            continue
                        extracted_bytes[0] += item.file_size
                        if extracted_bytes[0] > 1024 * 1024 * 1024:
                            raise ValueError("Распакованный архив превышает 1 ГБ")
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with archive.open(item) as src, target.open("wb") as dst:
                            shutil.copyfileobj(src, dst)

            safe_extract(archive_path, stage_dir)

            # Some published packages contain another ZIP inside the downloaded ZIP.
            # Unpack nested archives until the actual JustUs.exe + _internal folder is found.
            for depth in range(3):
                candidates = [stage_dir]
                candidates.extend(p for p in stage_dir.rglob("*") if p.is_dir())
                app_root = next((p for p in candidates
                                 if (p / "JustUs.exe").is_file() and (p / "_internal").is_dir()), None)
                if app_root:
                    break
                nested = [p for p in stage_dir.rglob("*.zip") if p.is_file()]
                if not nested:
                    break
                for index, nested_zip in enumerate(nested):
                    nested_dir = nested_zip.parent / (nested_zip.stem + "-extracted")
                    safe_extract(nested_zip, nested_dir)
                # Remove the nested ZIP payloads from the staged output.
                for nested_zip in nested:
                    nested_zip.unlink(missing_ok=True)
            else:
                app_root = None

            candidates = [stage_dir]
            candidates.extend(p for p in stage_dir.rglob("*") if p.is_dir())
            app_root = next((p for p in candidates
                             if (p / "JustUs.exe").is_file() and (p / "_internal").is_dir()), None)
            if not app_root:
                raise ValueError("Не найден JustUs.exe и папка _internal даже после распаковки вложенного ZIP")

            # Refuse to install an archive whose embedded UI build stamp does not
            # match the release selected by the updater.
            # Verify a dedicated build marker; PyInstaller may place data under _internal.
            staged_version = app_root / "portable-version.txt"
            if not staged_version.is_file():
                staged_version = app_root / "_internal" / "portable-version.txt"
            embedded_version = staged_version.read_text(encoding="utf-8-sig").strip() if staged_version.is_file() else ""
            if embedded_version != version:
                raise ValueError("Версия архива (" + (embedded_version or "не определена") + ") не совпадает с выпуском " + version + ". Файлы не заменены.")
            staged_shell = app_root / "desktop.html"
            if not staged_shell.is_file():
                staged_shell = app_root / "_internal" / "desktop.html"
            if not staged_shell.is_file():
                raise ValueError("В архиве не найден desktop.html. Файлы не заменены.")

            # Copy the real application root, not an outer wrapper directory.
            normalized_stage = work_dir / "ready"
            shutil.copytree(app_root, normalized_stage, dirs_exist_ok=True)
            stage_dir = normalized_stage

            script = work_dir / "apply-update.cmd"
            pid = os.getpid()
            target = str(install_dir)
            stage = str(stage_dir)
            exe = str(install_dir / "JustUs.exe")
            script.write_text(
                "@echo off\r\n"
                f'powershell -NoProfile -ExecutionPolicy Bypass -Command "while(Get-Process -Id {pid} -ErrorAction SilentlyContinue){{Start-Sleep -Seconds 1}}"\r\n'
                f'robocopy "{stage}" "{target}" /E /R:2 /W:1 /NFL /NDL /NJH /NJS >nul\r\n'
                "if %ERRORLEVEL% GEQ 8 exit /b %ERRORLEVEL%\r\n"
                f'start "" "{exe}"\r\n'
                f'timeout /t 3 /nobreak >nul\r\n'
                f'rmdir /s /q "{work_dir}"\r\n',
                encoding="utf-8",
            )
            flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
            subprocess.Popen(["cmd.exe", "/c", str(script)], cwd=str(install_dir),
                             creationflags=flags, close_fds=True)
            if _window is not None:
                _window.destroy()
            return {"scheduled": True, "version": version}
        except Exception as exc:
            return {"scheduled": False, "error": str(exc)}


def main():
    api = WindowApi()
    base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    shell_path = base_dir / "desktop.html"
    window = webview.create_window(
        "JustUs",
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
    global _window
    _window = window
    # Keep WebView cookies, auth session and local preferences outside the replaceable app folder.
    app_data = Path(os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or Path.home())
    storage_dir = app_data / "Werw" / "WebView"
    storage_dir.mkdir(parents=True, exist_ok=True)
    webview.start(debug=False, http_server=False, private_mode=False, storage_path=str(storage_dir))


if __name__ == "__main__":
    main()
