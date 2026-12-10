"""Config, letzte Suche und Watch-Zustand (privat, XDG-konform)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .paths import (
    config_dir,
    ensure_private_dir,
    state_dir,
    write_private_file,
)


def config_path() -> Path:
    return config_dir() / "config.json"


def _load_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load_config() -> dict:
    return _load_json(config_path())


def get_ort() -> str | None:
    value = load_config().get("ort")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def set_ort(ort: str) -> Path:
    path = config_path()
    payload = {"ort": ort.strip()}
    write_private_file(path, json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))
    return path


def last_search_path() -> Path:
    return state_dir() / "last.json"


def save_last_search(payload: dict) -> Path:
    path = last_search_path()
    write_private_file(path, json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    return path


def load_last_search() -> dict:
    return _load_json(last_search_path())


def _watch_filename(key: str) -> str:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    return f"watch-{digest}.json"


def watch_path(key: str) -> Path:
    return state_dir() / _watch_filename(key)


def load_watch(key: str) -> dict:
    return _load_json(watch_path(key))


def save_watch(key: str, payload: dict) -> Path:
    path = watch_path(key)
    write_private_file(path, json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    return path


def ensure_state_dir() -> Path:
    return ensure_private_dir(state_dir())
