"""Проверка новой версии KALIOPA в GitHub (приватный репозиторий).

Источник — последний релиз `abonent0007/KALIOPA`. Приватный репозиторий требует
авторизации, поэтому сначала пробуем `gh` (GitHub CLI пользователя,  credentials
уже настроены), затем — GitHub API с токеном из окружения (`NOVA_GITHUB_TOKEN`
или `GITHUB_TOKEN`). Без того и другого честно возвращаем ошибку, не выдавая её
за «обновлений нет».
"""

from __future__ import annotations

__all__ = ["REPO", "parse_version", "is_newer", "fetch_latest"]

import json
import os
import re
import shutil
import subprocess
import urllib.request

REPO = "abonent0007/KALIOPA"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
VERSION_RE = re.compile(r"(\d+(?:\.\d+)*)")
_GH_CANDIDATES = (
    r"C:\Users\Abonen0007\dev\gh\bin\gh.exe",
    r"C:\Program Files\GitHub CLI\gh.exe",
)


def parse_version(value) -> tuple[int, ...]:
    match = VERSION_RE.search(str(value or "").replace("KALIOPA", " "))
    if not match:
        return ()
    return tuple(int(part) for part in match.group(1).split("."))


def is_newer(candidate, current) -> bool:
    left, right = parse_version(candidate), parse_version(current)
    if not left or not right:
        return False
    return left > right


def _gh_path():
    found = shutil.which("gh")
    if found:
        return found
    for path in _GH_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def _via_gh(timeout: float) -> dict:
    exe = _gh_path()
    if not exe:
        raise RuntimeError("gh не найден")
    completed = subprocess.run(
        [exe, "release", "view", "--repo", REPO,
         "--json", "tagName,publishedAt,url"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout,
    )
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or "").strip()[:160] or "gh отказал")
    payload = json.loads(completed.stdout or "{}")
    tag = str(payload.get("tagName") or "")
    if not tag:
        raise RuntimeError("в ответе gh нет tagName")
    return {"version": tag, "url": str(payload.get("url") or ""),
            "published_at": str(payload.get("publishedAt") or ""), "source": "gh"}


def _via_api(timeout: float, proxy: str = "") -> dict:
    headers = {"Accept": "application/vnd.github+json",
               "User-Agent": "KALIOPA-update-check"}
    token = str(os.environ.get("NOVA_GITHUB_TOKEN")
                or os.environ.get("GITHUB_TOKEN") or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"https": proxy, "http": proxy}))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(API_LATEST, headers=headers)
    with opener.open(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8", "replace") or "{}")
    tag = str(payload.get("tag_name") or "")
    if not tag:
        raise RuntimeError("в ответе API нет tag_name")
    return {"version": tag,
            "url": str(payload.get("html_url") or ""),
            "published_at": str(payload.get("published_at") or ""), "source": "api"}


def fetch_latest(timeout: float = 20.0, proxy: str = "", log=None) -> dict:
    """Последний релиз или `{"error": ...}`. Никогда не бросает исключение."""
    errors = []
    for name, func in (("gh", lambda: _via_gh(timeout)),
                       ("api", lambda: _via_api(timeout, proxy))):
        try:
            result = func()
            if result.get("version"):
                result.setdefault("error", "")
                return result
        except Exception as exc:  # сеть/авторизация/формат — всё в отчёт
            errors.append(f"{name}: {type(exc).__name__}: {exc}")
    message = "; ".join(errors)[:200] or "не удалось получить релиз"
    if log:
        log(f"[Update] {message}")
    return {"version": "", "url": "", "published_at": "",
            "source": "", "error": message}
