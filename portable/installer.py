from __future__ import annotations

import base64
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
import threading
import urllib.error
import urllib.request
import zipfile
import ctypes
from pathlib import Path, PurePosixPath

import webview

APP_NAME = "JustUs"
MANIFEST_URL = "https://raw.githubusercontent.com/bdfka/Down/main/portable/latest.json"
ARCHIVE_NAME = "JustUs-Data.dat"
DEFAULT_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Programs" / APP_NAME
MAX_DOWNLOAD = 500 * 1024 * 1024
MAX_EXTRACTED = 1024 * 1024 * 1024

HTML = r"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>JustUs Setup</title>
<style>
:root{color-scheme:dark;--bg:#080b12;--panel:#101725;--panel2:#141e2e;--line:#253249;--text:#f4f7fc;--muted:#8795ad;--blue:#729cff;--cyan:#73d5ed}
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;background:var(--bg);color:var(--text);font:14px Inter,"Segoe UI",sans-serif}
body{background:radial-gradient(ellipse at 10% 0%,rgba(68,105,190,.22),transparent 42%),radial-gradient(ellipse at 95% 85%,rgba(72,155,190,.13),transparent 40%),#080b12}
#app{height:100%;display:flex;flex-direction:column;border:1px solid #29364b;border-radius:13px;overflow:hidden}
#titlebar{height:48px;flex:0 0 48px;background:rgba(5,8,14,.96);border-bottom:1px solid var(--line);display:flex;align-items:center;padding:0 13px;gap:10px;user-select:none}
.brand{display:flex;align-items:center;gap:9px;font-weight:800;font-size:14px;letter-spacing:.2px}.brand img{width:26px;height:26px;border-radius:8px;box-shadow:0 0 20px #628fff44}.tag{font-size:9px;letter-spacing:1.5px;color:#8290a9;font-weight:800;margin-left:4px}
#drag{flex:1;height:100%;cursor:move}.win{width:34px;height:29px;border:1px solid #283449;background:#111a29;color:#dce6f7;border-radius:8px;cursor:pointer;font-size:15px}.win:hover{background:#26344a}.win.close:hover{background:#e5484d;border-color:#e5484d}
main{flex:1;min-height:0;display:grid;grid-template-columns:1.05fr .95fr;gap:24px;padding:27px 30px 22px;overflow:auto}
.left{display:flex;flex-direction:column;min-width:0}.eyebrow{font-size:10px;font-weight:800;letter-spacing:2px;color:var(--blue);text-transform:uppercase}
h1{font-size:30px;line-height:1.12;letter-spacing:-1px;margin:12px 0 9px}.lead{font-size:13px;line-height:1.65;color:#a2aec2;max-width:450px}
.hero{margin-top:22px;position:relative;overflow:hidden;border:1px solid #2a3c59;border-radius:22px;padding:20px;background:linear-gradient(135deg,#182843dd,#101a2add 65%,#102631dd);box-shadow:0 20px 55px #0007;animation:float 6s ease-in-out infinite}
.hero:after{content:"";position:absolute;width:220px;height:220px;right:-80px;top:-105px;border-radius:50%;background:#76a9ff22;filter:blur(8px)}
.herohead{display:flex;align-items:center;gap:13px;position:relative;z-index:1}.herohead img{width:52px;height:52px;border-radius:16px;box-shadow:0 8px 28px #0007}.herohead b{display:block;font-size:17px}.herohead small{display:block;color:#9eacc2;margin-top:4px}
.featuregrid{display:grid;grid-template-columns:1fr 1fr;gap:9px;margin-top:20px;position:relative;z-index:1}
.feature{background:#ffffff09;border:1px solid #ffffff12;border-radius:13px;padding:11px 12px;transition:transform .2s,border-color .2s}.feature:hover{transform:translateY(-3px);border-color:#729cff88}.feature i{font-style:normal;font-size:17px}.feature b{display:block;font-size:11px;margin-top:6px}.feature small{display:block;color:#93a1b7;font-size:10px;margin-top:3px;line-height:1.4}
.steps{margin-top:22px}.steps h3{font-size:12px;margin:0 0 12px;color:#dfe8f8}.step{display:flex;gap:11px;margin:11px 0;align-items:flex-start}.num{flex:0 0 22px;height:22px;border-radius:8px;background:#243957;color:#a9c5ff;display:grid;place-items:center;font-size:10px;font-weight:800}.step b{font-size:11px}.step small{display:block;color:var(--muted);font-size:10px;margin-top:3px;line-height:1.5}
.right{min-width:0;display:flex;flex-direction:column}.card{background:linear-gradient(145deg,#121b2aee,#0d1420ee);border:1px solid var(--line);border-radius:19px;padding:19px;box-shadow:0 16px 42px #0005}
.cardhead{display:flex;align-items:center;justify-content:space-between;margin-bottom:15px}.cardhead b{font-size:13px}.pill{font-size:9px;color:#a9c5ff;background:#1a2a45;border:1px solid #2d456a;border-radius:30px;padding:5px 9px}
.fieldlabel{display:block;color:#a4b1c6;font-size:10px;font-weight:700;margin:14px 0 7px}.pathrow{display:flex;gap:8px}.pathrow input{min-width:0;flex:1;background:#080e18;border:1px solid #2b3a51;border-radius:10px;padding:11px;color:#eaf0fa;font-size:11px;outline:none}.pathrow input:focus{border-color:#6e97e9}.secondary{background:#1b2a40;border:1px solid #314663;color:#dce8fa;border-radius:10px;padding:0 12px;font-weight:700;font-size:10px;cursor:pointer}.secondary:hover{background:#263a58}
.checks{margin-top:13px;display:grid;gap:9px}.check{display:flex;align-items:center;gap:9px;color:#c5d0e0;font-size:11px;cursor:pointer}.check input{accent-color:#7199ed;width:15px;height:15px}
.info{margin-top:15px;padding:11px 12px;background:#0b1421;border:1px solid #202f45;border-radius:11px;display:flex;align-items:center;justify-content:space-between;gap:10px}.info small{display:block;color:#7f8ea7;font-size:9px}.info b{display:block;font-size:11px;margin-top:4px}.dot{width:8px;height:8px;border-radius:50%;background:#f0b65f;box-shadow:0 0 12px #f0b65f88}.dot.ok{background:#65d5a2;box-shadow:0 0 12px #65d5a288}
.progressbox{margin-top:17px}.progresslabel{display:flex;justify-content:space-between;align-items:center;color:#aebbd0;font-size:10px;margin-bottom:8px}.progresslabel strong{color:#eaf1ff;font-variant-numeric:tabular-nums}
.track{height:9px;background:#080e18;border:1px solid #25354b;border-radius:20px;overflow:hidden}.bar{height:100%;width:0%;border-radius:20px;background:linear-gradient(90deg,#527de0,#77c9ef);box-shadow:0 0 18px #6598ff88;transition:width .25s ease;position:relative}.bar:after{content:"";position:absolute;inset:0;background:linear-gradient(100deg,transparent,#ffffff55,transparent);animation:shine 1.5s linear infinite}
.status{min-height:34px;margin-top:9px;color:#8796ad;font-size:10px;line-height:1.5}
.actions{margin-top:auto;padding-top:17px;display:flex;gap:9px}.primary{flex:1;border:0;border-radius:11px;background:linear-gradient(110deg,#5b82df,#6f9fee);color:#fff;padding:13px 15px;font-size:12px;font-weight:800;cursor:pointer;box-shadow:0 8px 24px #527de044;transition:transform .2s,filter .2s}.primary:hover{filter:brightness(1.12);transform:translateY(-2px)}.primary:disabled{opacity:.42;cursor:wait;transform:none}.foot{font-size:9px;color:#63728a;text-align:center;margin-top:12px}
@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}@keyframes shine{0%{transform:translateX(-100%)}100%{transform:translateX(100%)}}
@media(max-width:760px){main{grid-template-columns:1fr;padding:20px;gap:16px}.hero{margin-top:15px}.steps{display:none}h1{font-size:25px}}
</style></head>
<body><div id="app">
<header id="titlebar"><div class="brand"><img src="__LOGO__"><span>JustUs</span><span class="tag">INSTALLER</span></div><div id="drag"></div><button class="win" onclick="window.pywebview.api.minimize()">−</button><button class="win close" onclick="window.pywebview.api.close()">×</button></header>
<main>
<section class="left">
<div class="eyebrow">ТВОЁ ОБЩЕНИЕ. ТВОЁ ПРОСТРАНСТВО.</div>
<h1>Добро пожаловать<br>в JustUs.</h1>
<div class="lead">Установи мессенджер за пару минут. Мы загрузим актуальную версию, подготовим файлы и создадим ярлыки — всё в одном приложении.</div>
<div class="hero"><div class="herohead"><img src="__LOGO__"><div><b>JustUs</b><small>Общайся. Создавай. Будь на связи.</small></div></div>
<div class="featuregrid">
<div class="feature"><i>✦</i><b>Личные сообщения</b><small>Общайся с друзьями в приватных чатах</small></div>
<div class="feature"><i>◉</i><b>Группы и каналы</b><small>Создавай сообщества и следи за новостями</small></div>
<div class="feature"><i>⌁</i><b>Звонки</b><small>Оставайся на связи голосом и видео</small></div>
<div class="feature"><i>▧</i><b>Стикеры и подарки</b><small>Выражай эмоции и отправляй сюрпризы</small></div>
</div></div>
<div class="steps"><h3>Как начать пользоваться</h3>
<div class="step"><span class="num">1</span><div><b>Установи приложение</b><small>Выбери папку и нажми «Установить JustUs».</small></div></div>
<div class="step"><span class="num">2</span><div><b>Войди или зарегистрируйся</b><small>Открой JustUs и следуй подсказкам на экране входа.</small></div></div>
<div class="step"><span class="num">3</span><div><b>Найди друзей</b><small>Используй поиск, создавай групповые чаты и подписывайся на каналы.</small></div></div>
</div>
</section>
<section class="right">
<div class="card">
<div class="cardhead"><b>Установка приложения</b><span class="pill">WINDOWS · WEBVIEW</span></div>
<label class="fieldlabel" for="path">Папка установки</label><div class="pathrow"><input id="path" spellcheck="false"><button class="secondary" onclick="browse()">Обзор</button></div>
<div class="checks"><label class="check"><input id="desktop" type="checkbox" checked> Ярлык на рабочем столе</label><label class="check"><input id="taskbar" type="checkbox"> Ярлык в папке панели задач</label><label class="check"><input type="checkbox" checked disabled> Ярлык в меню «Пуск» и поиске Windows</label></div>
<div class="info"><div><small>ПОСЛЕДНЯЯ СТАБИЛЬНАЯ ВЕРСИЯ</small><b id="version">Проверяем обновления…</b></div><span class="dot" id="dot"></span></div>
<div class="progressbox"><div class="progresslabel"><span id="statusTitle">Подготовка</span><strong id="percent">0%</strong></div><div class="track"><div class="bar" id="bar"></div></div><div class="status" id="status">Подключаемся к серверу JustUs…</div></div>
<div class="actions"><button class="primary" id="install" disabled onclick="install()">Загрузка…</button></div>
<div class="foot">Загрузчик JustUs · официальный выпуск из GitHub</div>
</div>
</section>
</main></div>
<script>
const $=id=>document.getElementById(id);let ready=false,installedPath=null;
async function browse(){const p=await window.pywebview.api.browse($('path').value);if(p)$('path').value=p}
async function install(){if(!ready)return;const b=$('install');b.disabled=true;b.textContent='Установка…';await window.pywebview.api.install($('path').value,$('desktop').checked,$('taskbar').checked)}
function setChecking(){$('version').textContent='Проверка…';$('status').textContent='Получаем актуальную версию JustUs…';$('dot').className='dot';$('install').disabled=true;$('install').textContent='Проверяем…';ready=false}
function setLatest(ok,version,message){$('version').textContent=version;$('status').textContent=message;$('dot').className=ok?'dot ok':'dot';$('install').disabled=false;$('install').textContent=ok?'Установить JustUs':'Повторить проверку';$('install').onclick=ok?install:()=>window.pywebview.api.check_latest($('path').value);ready=ok}
function setProgress(pct,title,message){$('bar').style.width=pct+'%';$('percent').textContent=Math.round(pct)+'%';$('statusTitle').textContent=title;$('status').textContent=message}
function setDone(path,version){installedPath=path;ready=false;$('bar').style.width='100%';$('percent').textContent='100%';$('statusTitle').textContent='Установка завершена';$('status').textContent='JustUs '+version+' установлен. Можно запускать приложение.';$('dot').className='dot ok';$('install').disabled=false;$('install').textContent='Запустить JustUs';$('install').onclick=()=>window.pywebview.api.launch(path)}
function setError(message){$('status').textContent=message;$('statusTitle').textContent='Не удалось завершить';$('install').disabled=false;$('install').textContent='Повторить';ready=true}
window.addEventListener('pywebviewready',async()=>{$('path').value=await window.pywebview.api.default_path();$('path').addEventListener('change',()=>window.pywebview.api.check_latest($('path').value));$('drag').addEventListener('mousedown',()=>window.pywebview.api.start_drag());await window.pywebview.api.check_latest($('path').value)});
</script></body></html>"""


def resource_path(name: str) -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / name


def ps_quote(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


class InstallerApi:
    def __init__(self):
        self.window = None
        self.latest = None
        self.desktop = True
        self.taskbar = False
        self.busy = False
        self.lock = threading.Lock()

    def _js(self, expression: str):
        try:
            if self.window:
                self.window.evaluate_js(expression)
        except Exception:
            pass

    def _progress(self, percent: float, title: str, message: str):
        safe = lambda x: json.dumps(str(x), ensure_ascii=False)
        self._js(f"setProgress({max(0,min(100,percent))},{safe(title)},{safe(message)})")

    def default_path(self):
        return str(DEFAULT_DIR)

    def start_drag(self):
        try:
            if self.window:
                self.window.start_drag()
            return True
        except Exception:
            return False

    def minimize(self):
        if self.window:
            self.window.minimize()
        return True

    def close(self):
        if self.window:
            self.window.destroy()
        return True

    def browse(self, current):
        try:
            result = self.window.create_file_dialog(webview.FOLDER_DIALOG, directory=current or str(DEFAULT_DIR))
            return result[0] if result else None
        except Exception:
            return None

    @staticmethod
    def _latest_release():
        # Keep release discovery and validation identical to portable/main.py.
        manifest_url = "https://raw.githubusercontent.com/bdfka/Down/main/portable/latest.json"
        request = urllib.request.Request(
            manifest_url,
            headers={"Accept": "application/json", "User-Agent": "JustUs-Portable-Updater"},
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            manifest = json.loads(response.read().decode("utf-8"))
        tag = manifest.get("tag_name", "")
        asset_url = manifest.get("download_url", "")
        if not (isinstance(tag, str) and tag.startswith("portable-") and tag[9:].isdigit()):
            raise ValueError("Некорректная версия в манифесте обновлений")
        expected_url = f"https://github.com/bdfka/Down/releases/download/{tag}/{ARCHIVE_NAME}"
        if asset_url != expected_url:
            raise ValueError("Некорректная ссылка на архив обновления")
        return {"tag_name": tag}, {"browser_download_url": asset_url}

    @staticmethod
    def _version_number(version):
        return int(version[9:]) if (
            isinstance(version, str)
            and version.startswith("portable-")
            and version[9:].isdigit()
        ) else -1

    def check_latest(self, target=None):
        self._js("setChecking()")

        def work():
            try:
                release, asset = self._latest_release()
                latest = release["tag_name"]
                latest_num = self._version_number(latest)
                installed = ""
                install_dir = Path(str(target)).expanduser() if target else DEFAULT_DIR
                marker = install_dir / "portable-version.txt"
                if marker.is_file():
                    installed = marker.read_text(encoding="ascii", errors="ignore").strip()
                current_num = self._version_number(installed)
                self.latest = (latest, asset["browser_download_url"])
                if current_num < 0:
                    message = "Найдена последняя версия. Готово к установке."
                elif latest_num > current_num:
                    message = f"Доступно обновление: {installed} → {latest}."
                elif latest_num == current_num:
                    message = f"Уже установлена актуальная версия {installed}. Можно переустановить."
                else:
                    message = f"В папке установлена версия новее ({installed})."
                self._js(f"setLatest(true,{json.dumps(latest,ensure_ascii=False)},{json.dumps(message,ensure_ascii=False)})")
            except Exception as exc:
                self.latest = None
                self._js(f"setLatest(false,'Версия недоступна',{json.dumps('Не удалось проверить обновления: '+str(exc),ensure_ascii=False)})")
        threading.Thread(target=work, daemon=True).start()
        return True

    def install(self, target, desktop=True, taskbar=False):
        with self.lock:
            if self.busy:
                return False
            if not self.latest:
                self.check_latest()
                return False
            self.busy = True
        dest = Path(str(target)).expanduser()
        if not str(dest).strip() or dest.drive == "" or str(dest) in (".", ""):
            with self.lock:
                self.busy = False
            self._js("setError('Выбери корректную папку установки.')")
            return False
        self.desktop, self.taskbar = bool(desktop), bool(taskbar)
        threading.Thread(target=self._install_worker, args=(dest,), daemon=True).start()
        return True

    def _install_worker(self, dest: Path):
        try:
            tag, url = self.latest
            with tempfile.TemporaryDirectory(prefix="justus-setup-") as tmp:
                tmp = Path(tmp)
                archive_path = tmp / "justus.zip"
                req = urllib.request.Request(
                    url,
                    headers={"User-Agent": "JustUs-Setup", "Accept": "application/octet-stream"},
                )
                downloaded = False
                last_error = None
                for attempt in range(1, 4):
                    self._progress(
                        1, "Загрузка",
                        f"Подключаемся к GitHub… попытка {attempt} из 3",
                    )
                    try:
                        with urllib.request.urlopen(req, timeout=20) as response:
                            total = int(response.headers.get("Content-Length", "0") or 0)
                            received = 0
                            with archive_path.open("wb") as out:
                                while True:
                                    chunk = response.read(1024 * 1024)
                                    if not chunk:
                                        break
                                    received += len(chunk)
                                    if received > MAX_DOWNLOAD:
                                        raise ValueError("Архив превышает допустимый размер 500 МБ")
                                    out.write(chunk)
                                    pct = min(52, 2 + received * 50 / total) if total else min(45, 2 + received / (1024*1024))
                                    self._progress(
                                        pct, "Загрузка файлов",
                                        f"Скачано {received // (1024*1024)} МБ",
                                    )
                        downloaded = True
                        break
                    except urllib.error.HTTPError as exc:
                        last_error = exc
                        if exc.code not in (408, 429, 500, 502, 503, 504):
                            raise RuntimeError(
                                f"GitHub вернул HTTP {exc.code} при скачивании файлов"
                            ) from exc
                    except (urllib.error.URLError, TimeoutError, OSError) as exc:
                        last_error = exc
                    archive_path.unlink(missing_ok=True)
                    if attempt < 3:
                        self._progress(
                            1, "Повторное подключение",
                            f"Сервер не ответил. Повторяем подключение ({attempt + 1}/3)…",
                        )
                        time.sleep(1)
                if not downloaded:
                    raise RuntimeError(
                        "Не удалось подключиться к GitHub после 3 попыток. "
                        f"Проверьте интернет или доступ к github.com. Причина: {last_error}"
                    )
                self._progress(55, "Проверка", "Проверяем архив и подготавливаем установку…")
                stage = tmp / "unpacked"
                stage.mkdir()
                extracted = 0
                with zipfile.ZipFile(archive_path) as zf:
                    for item in zf.infolist():
                        name = item.filename.replace("\\\\", "/")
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
                        if extracted > MAX_EXTRACTED:
                            raise ValueError("Распакованный пакет слишком большой")
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with zf.open(item) as src, target.open("wb") as out:
                            shutil.copyfileobj(src, out)
                app_root = next((p for p in [stage, *[x for x in stage.rglob("*") if x.is_dir()]] if (p / "JustUs.exe").is_file() and (p / "_internal").is_dir()), None)
                if app_root is None:
                    raise ValueError("В выпуске не найдено приложение JustUs")
                self._progress(70, "Установка", "Копируем файлы приложения на компьютер…")
                dest.mkdir(parents=True, exist_ok=True)
                if (dest / "JustUs.exe").exists():
                    try:
                        subprocess.run(["taskkill", "/IM", "JustUs.exe", "/T", "/F"], capture_output=True, timeout=10)
                    except Exception:
                        pass
                files = [p for p in app_root.rglob("*") if p.is_file()]
                total_files = max(1, len(files))
                for i, src in enumerate(files, 1):
                    rel = src.relative_to(app_root)
                    target = dest / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, target)
                    self._progress(70 + 27 * i / total_files, "Установка файлов", f"Подготовлено {i} из {total_files} файлов")
                self._create_shortcuts(dest)
            self._js(f"setDone({json.dumps(str(dest),ensure_ascii=False)},{json.dumps(tag)})")
        except Exception as exc:
            self._js(f"setError({json.dumps('Установка не завершена: '+str(exc),ensure_ascii=False)})")
        finally:
            with self.lock:
                self.busy = False

    def _create_shortcuts(self, dest: Path):
        exe = dest / "JustUs.exe"
        start = Path(os.environ.get("APPDATA", Path.home())) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "JustUs.lnk"
        self._shortcut(start, exe)
        if self.desktop:
            desktop = Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop" / "JustUs.lnk"
            self._shortcut(desktop, exe)
        if self.taskbar:
            pinned = Path(os.environ.get("APPDATA", Path.home())) / "Microsoft" / "Internet Explorer" / "Quick Launch" / "User Pinned" / "TaskBar" / "JustUs.lnk"
            self._shortcut(pinned, exe)

    @staticmethod
    def _shortcut(link: Path, exe: Path):
        link.parent.mkdir(parents=True, exist_ok=True)
        ps = "$s=(New-Object -ComObject WScript.Shell).CreateShortcut(" + ps_quote(link) + ");$s.TargetPath=" + ps_quote(exe) + ";$s.WorkingDirectory=" + ps_quote(exe.parent) + ";$s.IconLocation=" + ps_quote(exe) + ";$s.Save()"
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=20)

    def launch(self, directory):
        exe = Path(directory) / "JustUs.exe"
        if exe.is_file():
            os.startfile(str(exe))
        if self.window:
            self.window.destroy()
        return True


def _log_path() -> Path:
    root = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "JustUs"
    root.mkdir(parents=True, exist_ok=True)
    return root / "installer.log"


def _runtime_executable() -> Path | None:
    roots = [
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Microsoft" / "EdgeWebView" / "Application",
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Microsoft" / "EdgeWebView" / "Application",
        Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Microsoft" / "EdgeWebView" / "Application",
    ]
    for root in roots:
        if root.is_dir():
            for candidate in root.glob("*/msedgewebview2.exe"):
                return candidate
    return None


def _ensure_webview2() -> None:
    if _runtime_executable():
        return
    logging.info("WebView2 Runtime missing; installing Microsoft Evergreen bootstrapper")
    installer = Path(tempfile.gettempdir()) / "MicrosoftEdgeWebView2Setup.exe"
    request = urllib.request.Request(
        "https://go.microsoft.com/fwlink/p/?LinkId=2124703",
        headers={"User-Agent": "JustUs-Setup"},
    )
    with urllib.request.urlopen(request, timeout=60) as response, installer.open("wb") as out:
        shutil.copyfileobj(response, out)
    result = subprocess.run(
        [str(installer), "/silent", "/install"],
        capture_output=True, text=True, timeout=300,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    logging.info("WebView2 bootstrapper exit code: %s", result.returncode)
    if result.returncode not in (0, 3010) or not _runtime_executable():
        raise RuntimeError(
            "Не удалось установить Microsoft Edge WebView2 Runtime. "
            "Проверь подключение к интернету и попробуй снова."
        )


def main():
    if os.name != "nt":
        raise SystemExit("Установщик JustUs предназначен для Windows.")
    logging.basicConfig(
        filename=str(_log_path()), level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        _ensure_webview2()
        logo = resource_path("justus.png")
        if logo.is_file():
            encoded = base64.b64encode(logo.read_bytes()).decode("ascii")
            html = HTML.replace("__LOGO__", "data:image/png;base64," + encoded)
        else:
            html = HTML.replace("__LOGO__", "")
        # Avoid WebView2 NavigateToString: it can fail with E_INVALIDARG for
        # large inline documents/data URIs. Load the same UI from a local file.
        app_data = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "JustUs"
        app_data.mkdir(parents=True, exist_ok=True)
        ui_file = app_data / "installer-ui.html"
        ui_file.write_text(html, encoding="utf-8")
        logging.info("Installer UI written to %s (%s UTF-8 bytes)", ui_file, ui_file.stat().st_size)

        api = InstallerApi()
        window = webview.create_window(
            "JustUs Setup", url=ui_file.resolve().as_uri(), js_api=api,
            width=940, height=760, min_size=(680, 650), resizable=True,
            frameless=True, background_color="#080b12", easy_drag=False,
        )
        api.window = window
        webview.start(
            debug=False, http_server=False, gui="edgechromium",
            storage_path=str(app_data / "WebView2"),
        )
    except Exception as exc:
        logging.exception("Installer startup failed")
        ctypes.windll.user32.MessageBoxW(
            0,
            "Не удалось открыть установщик JustUs.\\n\\n"
            + str(exc)
            + "\\n\\nПодробности: "
            + str(_log_path()),
            "JustUs — ошибка запуска",
            0x10,
        )


if __name__ == "__main__":
    main()
