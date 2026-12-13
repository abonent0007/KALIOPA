"""Настройки массовой генерации WARP (группа «AWG Cloudflare»).

Профиль конфига: `legacy` (Jc/Jmin/Jmax + I1), `awg2`, `awg3`, `awg31`.
По умолчанию — `awg3`: случайные тайминги, ContentPaddingAddition и цепочки
I2..I5 дают современной AmneziaWG более сильную защиту трафика.
"""

from __future__ import annotations

__all__ = ["FILENAME", "DEFAULTS", "PROFILES", "normalize", "load", "save"]

import json
import os
import re

FILENAME = "warp-batch-settings.json"
TEMP_DIRNAME = "temp"

PROFILES = {
    "legacy": "AWG 1.5 (junk)",
    "awg2": "AWG 2.0",
    "awg3": "AWG 3.0",
    "awg31": "AWG 3.1",
}
DEFAULTS = {"profile": "awg3"}

_PROFILE_RE = re.compile(r"^[a-z0-9]+$")


def normalize(raw) -> dict:
    data = raw if isinstance(raw, dict) else {}
    profile = str(data.get("profile") or "").strip().lower()
    return {"profile": profile if profile in PROFILES else DEFAULTS["profile"]}


def load(base_dir) -> dict:
    try:
        with open(os.path.join(str(base_dir), TEMP_DIRNAME, FILENAME), "r",
                  encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return dict(DEFAULTS)
    return normalize(payload)


def save(base_dir, raw) -> dict:
    data = normalize(raw)
    path = os.path.join(str(base_dir), TEMP_DIRNAME, FILENAME)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
        os.replace(tmp, path)
    except OSError:
        return data
    return data
