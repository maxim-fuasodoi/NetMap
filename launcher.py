"""Запуск одной командой: venv, зависимости, вендор, бэкап, миграции, сервер, браузер."""

from __future__ import annotations

import argparse
import hashlib
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from contextlib import closing
from datetime import datetime
from pathlib import Path

from netmap.settings.base import env_int

BASE_DIR = Path(__file__).resolve().parent
VENV_DIR = BASE_DIR / "venv"
DATA_DIR = BASE_DIR / "data"
DB_FILE = DATA_DIR / "db.sqlite3"
BACKUP_DIR = DATA_DIR / "backups"
ENV_FILE = BASE_DIR / ".env"
ENV_EXAMPLE = BASE_DIR / ".env.example"
REQUIREMENTS = ("requirements.txt", "requirements-dev.txt")
SEED_COMMAND = BASE_DIR / "maps" / "management" / "commands" / "seed_demo.py"
FETCH_SCRIPT = BASE_DIR / "tools" / "fetch_vendor.py"
REQUIRED_ASSETS = (
    "static/vendor/bootstrap/bootstrap.min.css",
    "static/vendor/bootstrap/bootstrap.bundle.min.js",
    "static/vendor/cytoscape/cytoscape.min.js",
)
BACKUP_KEEP = 14
PORT_RANGE = 10


def log(message: str) -> None:
    print(f"[netmap] {message}", flush=True)


def venv_python() -> Path:
    return VENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def in_venv() -> bool:
    return sys.prefix != sys.base_prefix


def ensure_venv() -> None:
    if in_venv():
        return
    interpreter = venv_python()
    if not interpreter.exists():
        log("создаю виртуальное окружение venv/")
        subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], check=True, cwd=BASE_DIR)
    log("перезапускаю лаунчер внутри venv")
    command = [str(interpreter), "-u", str(Path(__file__).resolve()), *sys.argv[1:]]
    raise SystemExit(subprocess.call(command, cwd=BASE_DIR))


def requirements_digest() -> str:
    digest = hashlib.sha256()
    for name in REQUIREMENTS:
        path = BASE_DIR / name
        if path.exists():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def install_dependencies() -> None:
    marker = VENV_DIR / ".installed"
    digest = requirements_digest()
    if marker.exists() and marker.read_text(encoding="utf-8").strip() == digest:
        return
    log("устанавливаю зависимости")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "-r",
            str(BASE_DIR / "requirements-dev.txt"),
        ],
        check=True,
        cwd=BASE_DIR,
    )
    marker.write_text(digest, encoding="utf-8")


def ensure_env() -> None:
    if ENV_FILE.exists():
        return
    content = ENV_EXAMPLE.read_text(encoding="utf-8") if ENV_EXAMPLE.exists() else ""
    key_line = f"DJANGO_SECRET_KEY={secrets.token_urlsafe(50)}"
    if "DJANGO_SECRET_KEY=" in content:
        content = content.replace("DJANGO_SECRET_KEY=", key_line, 1)
    else:
        content = f"{key_line}\n{content}"
    ENV_FILE.write_text(content, encoding="utf-8")
    log("создан .env с новым секретным ключом")


def ensure_vendor() -> None:
    if all((BASE_DIR / relative).exists() for relative in REQUIRED_ASSETS):
        return
    log("загружаю вендорные файлы")
    subprocess.run([sys.executable, str(FETCH_SCRIPT)], check=True, cwd=BASE_DIR)


def backup_database() -> None:
    if not DB_FILE.exists():
        return
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = BACKUP_DIR / f"db-{stamp}.sqlite3"
    with closing(sqlite3.connect(DB_FILE)) as source, closing(sqlite3.connect(target)) as copy:
        source.backup(copy)
    for path in sorted(BACKUP_DIR.glob("db-*.sqlite3"))[:-BACKUP_KEEP]:
        path.unlink()
    log(f"резервная копия БД: {target.name}")


def child_env() -> dict[str, str]:
    return {
        **os.environ,
        "PYTHONUNBUFFERED": "1",
        "DJANGO_SETTINGS_MODULE": os.environ.get("DJANGO_SETTINGS_MODULE", "netmap.settings.dev"),
    }


def manage(*args: str) -> None:
    subprocess.run(
        [sys.executable, "-u", "manage.py", *args],
        check=True,
        cwd=BASE_DIR,
        env=child_env(),
    )


def pick_port(preferred: int) -> int:
    for port in range(preferred, preferred + PORT_RANGE):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
        if port != preferred:
            log(f"порт {preferred} занят, используется {port}")
        return port
    raise SystemExit("Не найден свободный порт в диапазоне 8000-8009.")


def wait_until_ready(url: str, attempts: int = 60) -> bool:
    for _ in range(attempts):
        try:
            urllib.request.urlopen(url, timeout=1)
        except urllib.error.HTTPError:
            return True
        except (urllib.error.URLError, OSError):
            time.sleep(0.5)
        else:
            return True
    return False


def serve(port: int, open_browser: bool) -> int:
    url = f"http://127.0.0.1:{port}/"
    log(f"сервер: {url}  (остановка — Ctrl+C)")

    server = subprocess.Popen(
        [sys.executable, "-u", "manage.py", "runserver", f"127.0.0.1:{port}", "--noreload"],
        cwd=BASE_DIR,
        env=child_env(),
    )
    try:
        if open_browser and wait_until_ready(url):
            webbrowser.open(url)
        return server.wait()
    except KeyboardInterrupt:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Локальный запуск «Сетевой карты»")
    parser.add_argument("--no-browser", action="store_true", help="не открывать браузер")
    args = parser.parse_args()

    ensure_venv()
    install_dependencies()
    ensure_env()
    ensure_vendor()
    backup_database()
    manage("migrate", "--noinput")
    if SEED_COMMAND.exists():
        manage("seed_demo")
    return serve(pick_port(env_int("NETMAP_PORT", 8000)), not args.no_browser)


if __name__ == "__main__":
    raise SystemExit(main())
