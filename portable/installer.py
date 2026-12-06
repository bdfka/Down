from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_NAME = "JustUs"
MANIFEST_URL = "https://raw.githubusercontent.com/bdfka/Down/main/portable/latest.json"
ARCHIVE_NAME = "Down-Windows-WebView-Portable.zip"
DEFAULT_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Programs" / APP_NAME
MAX_DOWNLOAD = 500 * 1024 * 1024
BG = "#f3f6fc"
INK = "#182235"
MUTED = "#758198"
BLUE = "#536fa9"
DARK = "#090b12"


def resource_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / name


class Installer:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Установка JustUs")
        self.root.geometry("680x570")
        self.root.minsize(620, 530)
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.events: queue.Queue = queue.Queue()
        self.busy = False
        self.latest = None
        self.target = tk.StringVar(value=str(DEFAULT_DIR))
        self.desktop = tk.BooleanVar(value=True)
        self.taskbar = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Проверяем последнюю версию JustUs…")
        self.version = tk.StringVar(value="Ищем актуальный выпуск")
        self.percent = tk.DoubleVar(value=0)
        self._build()
        self._load_logo()
        self.root.after(120, self._poll)
        self.root.after(250, self._check_latest)

    def _build(self):
        top = tk.Frame(self.root, bg=DARK, height=62)
        top.pack(fill="x")
        top.pack_propagate(False)
        tk.Label(top, text="◆", fg="#8fb5ff", bg=DARK, font=("Segoe UI", 20, "bold")).pack(side="left", padx=(22, 10))
        tk.Label(top, text="JustUs", fg="#ffffff", bg=DARK, font=("Segoe UI", 16, "bold")).pack(side="left")
        tk.Label(top, text="УСТАНОВЩИК", fg="#8490a5", bg=DARK, font=("Segoe UI", 8, "bold")).pack(side="left", padx=12, pady=(7, 0))
        tk.Button(top, text="×", command=self.root.destroy, bg=DARK, fg="#cbd3e1", activebackground="#e5484d", activeforeground="white", bd=0, font=("Segoe UI", 18), width=3).pack(side="right", fill="y")

        body = tk.Frame(self.root, bg=BG, padx=34, pady=25)
        body.pack(fill="both", expand=True)
        hero = tk.Frame(body, bg=BG)
        hero.pack(fill="x", pady=(0, 20))
        self.logo_label = tk.Label(hero, text="J", bg="#e4ebfa", fg=BLUE, font=("Segoe UI", 24, "bold"), width=3, height=2)
        self.logo_label.pack(side="left", padx=(0, 16))
        texts = tk.Frame(hero, bg=BG)
        texts.pack(side="left", fill="x", expand=True)
        tk.Label(texts, text="Установка JustUs", bg=BG, fg=INK, font=("Segoe UI", 22, "bold")).pack(anchor="w")
        tk.Label(texts, text="Мессенджер, который всегда рядом", bg=BG, fg=MUTED, font=("Segoe UI", 10)).pack(anchor="w", pady=(4, 0))

        card = tk.Frame(body, bg="#ffffff", highlightthickness=1, highlightbackground="#dfe6f2")
        card.pack(fill="x", pady=(0, 14))
        inner = tk.Frame(card, bg="#ffffff", padx=20, pady=17)
        inner.pack(fill="x")
        tk.Label(inner, text="АКТУАЛЬНАЯ ВЕРСИЯ", bg="#ffffff", fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(inner, textvariable=self.version, bg="#ffffff", fg=INK, font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(5, 0))

        tk.Label(body, text="Папка установки", bg=BG, fg=INK, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(2, 7))
        pathrow = tk.Frame(body, bg=BG)
        pathrow.pack(fill="x")
        self.path_entry = tk.Entry(pathrow, textvariable=self.target, relief="flat", bg="#ffffff", fg=INK, insertbackground=INK, font=("Segoe UI", 10), highlightthickness=1, highlightbackground="#dfe6f2")
        self.path_entry.pack(side="left", fill="x", expand=True, ipady=10, padx=(0, 8))
        tk.Button(pathrow, text="Обзор…", command=self._browse, bg="#e7edf8", fg=INK, activebackground="#dbe5f6", relief="flat", padx=15, pady=8, font=("Segoe UI", 9, "bold")).pack(side="right")

        checks = tk.Frame(body, bg=BG)
        checks.pack(fill="x", pady=(14, 14))
        self._check(checks, "Ярлык на рабочем столе", self.desktop).pack(anchor="w", pady=3)
        self._check(checks, "Добавить ярлык в панель задач", self.taskbar).pack(anchor="w", pady=3)
        tk.Label(body, text="Ход установки", bg=BG, fg=INK, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(2, 7))
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("JustUs.Horizontal.TProgressbar", troughcolor="#e2e9f4", background=BLUE, bordercolor="#e2e9f4", lightcolor=BLUE, darkcolor=BLUE, thickness=10)
        self.progress = ttk.Progressbar(body, style="JustUs.Horizontal.TProgressbar", maximum=100, variable=self.percent)
        self.progress.pack(fill="x")
        tk.Label(body, textvariable=self.status, bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w").pack(fill="x", pady=(8, 0))

        footer = tk.Frame(body, bg=BG)
        footer.pack(side="bottom", fill="x", pady=(18, 0))
        tk.Label(footer, text="Загрузчик автоматически выберет последний стабильный выпуск.", bg=BG, fg=MUTED, font=("Segoe UI", 8)).pack(side="left")
        self.install_btn = tk.Button(footer, text="Установить JustUs", command=self._install, bg=BLUE, fg="white", activebackground="#405c96", activeforeground="white", relief="flat", padx=22, pady=12, font=("Segoe UI", 10, "bold"), cursor="hand2", state="disabled")
        self.install_btn.pack(side="right")

    @staticmethod
    def _check(parent, label, variable):
        return tk.Checkbutton(parent, text=label, variable=variable, bg=BG, fg=INK, activebackground=BG, activeforeground=INK, selectcolor="#ffffff", font=("Segoe UI", 9), bd=0, highlightthickness=0)

    def _load_logo(self):
        try:
            self.logo_image = tk.PhotoImage(file=str(resource_path("justus.png")))
            self.logo_label.configure(image=self.logo_image, text="", bg=BG, width=58, height=58)
        except Exception:
            pass

    def _browse(self):
        chosen = filedialog.askdirectory(initialdir=self.target.get() or str(DEFAULT_DIR), title="Выберите папку установки")
        if chosen:
            self.target.set(chosen)

    def _check_latest(self):
        def work():
            try:
                req = urllib.request.Request(MANIFEST_URL, headers={"User-Agent": "JustUs-Setup"})
                with urllib.request.urlopen(req, timeout=20) as response:
                    data = json.loads(response.read().decode("utf-8"))
                tag, url = data.get("tag_name", ""), data.get("download_url", "")
                if not (isinstance(tag, str) and tag.startswith("portable-") and tag[9:].isdigit()):
                    raise ValueError("Манифест содержит некорректный номер версии")
                expected = f"https://github.com/bdfka/Down/releases/download/{tag}/{ARCHIVE_NAME}"
                if url != expected:
                    raise ValueError("Ссылка на пакет не совпадает с версией")
                self.events.put(("latest", (tag, url)))
            except Exception as exc:
                self.events.put(("error", "Не удалось найти последнюю версию: " + str(exc)))
        threading.Thread(target=work, daemon=True).start()

    def _install(self):
        if self.busy or not self.latest:
            return
        dest = Path(self.target.get()).expanduser()
        if not str(dest).strip():
            messagebox.showerror("JustUs", "Укажи папку установки.")
            return
        self.busy = True
        self.install_btn.configure(state="disabled", text="Установка…")
        self.path_entry.configure(state="disabled")
        self.status.set("Подготавливаем установку…")
        threading.Thread(target=self._install_worker, args=(dest,), daemon=True).start()

    def _install_worker(self, dest: Path):
        try:
            tag, url = self.latest
            with tempfile.TemporaryDirectory(prefix="justus-setup-") as tmp:
                archive_path = Path(tmp) / "justus.zip"
                req = urllib.request.Request(url, headers={"User-Agent": "JustUs-Setup"})
                with urllib.request.urlopen(req, timeout=60) as response:
                    total = int(response.headers.get("Content-Length", "0") or 0)
                    received = 0
                    with archive_path.open("wb") as out:
                        while True:
                            chunk = response.read(1024 * 1024)
                            if not chunk:
                                break
                            received += len(chunk)
                            if received > MAX_DOWNLOAD:
                                raise ValueError("Размер пакета превышает 500 МБ")
                            out.write(chunk)
                            pct = min(55, received * 55 / total) if total else 15
                            self.events.put(("progress", (pct, f"Скачиваем {tag}… {received // (1024*1024)} МБ")))
                self.events.put(("progress", (58, "Проверяем и распаковываем файлы…")))
                stage = Path(tmp) / "unpacked"
                stage.mkdir()
                extracted = 0
                with zipfile.ZipFile(archive_path) as zf:
                    for item in zf.infolist():
                        name = item.filename.replace("\\", "/")
                        rel = PurePosixPath(name)
                        if rel.is_absolute() or ".." in rel.parts or (rel.parts and ":" in rel.parts[0]):
                            raise ValueError("В архиве обнаружен небезопасный путь")
                        mode = (item.external_attr >> 16) & 0xFFFF
                        if mode and (mode & 0o170000) not in (0, 0o100000, 0o040000):
                            raise ValueError("В архиве обнаружен неподдерживаемый тип файла")
                        target = stage.joinpath(*rel.parts)
                        if item.is_dir():
                            target.mkdir(parents=True, exist_ok=True)
                            continue
                        extracted += item.file_size
                        if extracted > 1024 * 1024 * 1024:
                            raise ValueError("Распакованный пакет слишком большой")
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with zf.open(item) as src, target.open("wb") as out:
                            shutil.copyfileobj(src, out)
                app_root = next((p for p in [stage, *[x for x in stage.rglob("*") if x.is_dir()]] if (p / "JustUs.exe").is_file() and (p / "_internal").is_dir()), None)
                if app_root is None:
                    raise ValueError("В выпуске не найдено приложение JustUs")
                self.events.put(("progress", (70, "Проверяем установленную сборку…")))
                dest.mkdir(parents=True, exist_ok=True)
                if (dest / "JustUs.exe").exists():
                    try:
                        subprocess.run(["taskkill", "/IM", "JustUs.exe", "/T", "/F"], capture_output=True, timeout=10)
                    except Exception:
                        pass
                self.events.put(("progress", (76, "Копируем файлы приложения…")))
                files = [p for p in app_root.rglob("*") if p.is_file()]
                total_files = max(1, len(files))
                for i, src in enumerate(files, 1):
                    rel = src.relative_to(app_root)
                    target = dest / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, target)
                    self.events.put(("progress", (76 + 19 * i / total_files, f"Устанавливаем файлы… {i}/{total_files}")))
                self._create_shortcuts(dest)
                self.events.put(("done", (str(dest), tag)))
        except Exception as exc:
            self.events.put(("error", "Установка не завершена: " + str(exc)))

    def _create_shortcuts(self, dest: Path):
        exe = dest / "JustUs.exe"
        start = Path(os.environ.get("APPDATA", Path.home())) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "JustUs.lnk"
        self._shortcut(start, exe)
        if self.desktop.get():
            desktop = Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop" / "JustUs.lnk"
            self._shortcut(desktop, exe)
        if self.taskbar.get():
            pinned = Path(os.environ.get("APPDATA", Path.home())) / "Microsoft" / "Internet Explorer" / "Quick Launch" / "User Pinned" / "TaskBar" / "JustUs.lnk"
            self._shortcut(pinned, exe)

    @staticmethod
    def _shortcut(link: Path, exe: Path):
        link.parent.mkdir(parents=True, exist_ok=True)
        ps = "$s=(New-Object -ComObject WScript.Shell).CreateShortcut(" + json.dumps(str(link)) + ");$s.TargetPath=" + json.dumps(str(exe)) + ";$s.WorkingDirectory=" + json.dumps(str(exe.parent)) + ";$s.IconLocation=" + json.dumps(str(exe)) + ";$s.Save()"
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=20)

    def _poll(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == "latest":
                    self.latest = data
                    self.version.set(data[0] + " · последняя доступная")
                    self.status.set("Найдена актуальная версия. Можно устанавливать.")
                    self.install_btn.configure(state="normal")
                elif kind == "progress":
                    pct, label = data
                    self.percent.set(pct)
                    self.status.set(label)
                elif kind == "done":
                    dest, tag = data
                    self.percent.set(100)
                    self.status.set("Готово! " + tag + " установлена.")
                    self.install_btn.configure(text="Запустить JustUs", state="normal", command=lambda: self._launch(dest))
                    self.path_entry.configure(state="normal")
                    self.busy = False
                    messagebox.showinfo("JustUs установлен", "JustUs успешно установлен в:\n" + dest)
                elif kind == "error":
                    self.status.set(data)
                    self.install_btn.configure(text="Повторить", state="normal")
                    self.path_entry.configure(state="normal")
                    self.busy = False
                    messagebox.showerror("Установка JustUs", data)
        except queue.Empty:
            pass
        self.root.after(120, self._poll)

    def _launch(self, dest):
        exe = Path(dest) / "JustUs.exe"
        if exe.is_file():
            os.startfile(str(exe))
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit("Установщик JustUs предназначен для Windows.")
    Installer().run()
