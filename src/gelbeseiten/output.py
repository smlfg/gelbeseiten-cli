"""Ausgabewahl: lesbarer Text im TTY, JSON bei --json oder Pipe."""

from __future__ import annotations

import json
import sys


def wants_json(args) -> bool:  # noqa: ANN001
    return bool(getattr(args, "json", False)) or not sys.stdout.isatty()


def emit_json(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")


def emit(args, payload: dict, text: str, *, force_text: bool = False) -> None:  # noqa: ANN001
    if getattr(args, "json", False):
        emit_json(payload)
        return
    if force_text:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        return
    if not sys.stdout.isatty():
        emit_json(payload)
        return
    sys.stdout.write(text if text.endswith("\n") else text + "\n")
