"""Gemeinsame Helfer für die Akzeptanztests von gelbeseiten.

Die Tests starten das Tool als Subprozess (``python -m gelbeseiten``) gegen den
Fake-Server aus ``tests/harness/fake_server.py``. Bis der Code in Schritt 4
existiert, sind die Tests rot; sie sammeln aber fehlerfrei.
"""

from __future__ import annotations

import json
import os
import pty
import select
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
HARNESS = REPO / "tests" / "harness"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

from fake_server import FakeServer  # noqa: E402
from ux_spec import Route, parse  # noqa: E402

TODAY = "2026-12-10"
FIXTURES = "tests/fixtures/ux"

SITEMAP_ROUTES = [
    Route("GET", "/branchenbuch/sitemap.xml", f"{FIXTURES}/sitemap.xml", 200, "application/xml"),
    Route(
        "GET",
        "/branchenbuch/Branche.Branchen.xml-1.xml.gz",
        f"{FIXTURES}/branchen_sitemap.xml.gz",
        200,
        "application/gzip",
    ),
    Route(
        "GET",
        "/branchenbuch/Branche.Branchen.xml",
        f"{FIXTURES}/branchen_sitemap.xml",
        200,
        "application/xml",
    ),
]


def spec_with(extra: list[Route] | None = None):
    """UX-Spec mit zusätzlichen Routen; ``extra`` gewinnt gegen die UX-Routen."""
    spec = parse(REPO / "docs" / "UX.md")
    spec.routes = list(extra or []) + SITEMAP_ROUTES + spec.routes
    return spec


def make_home() -> Path:
    root = REPO / "scratch" / "tmp"
    root.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="accept-", dir=root))


def cli_env(home: Path, base_url: str | None = None, extra: dict | None = None) -> dict:
    pythonpath = [str(REPO / "src"), str(REPO)]
    if os.environ.get("PYTHONPATH"):
        pythonpath.append(os.environ["PYTHONPATH"])
    env = dict(os.environ)
    env.update(
        {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / "config"),
            "XDG_STATE_HOME": str(home / "state"),
            "XDG_CACHE_HOME": str(home / "cache"),
            "TMPDIR": str(REPO / "scratch" / "tmp"),
            "PYTHONPATH": os.pathsep.join(pythonpath),
            "GELBESEITEN_HEUTE": TODAY,
            "NO_COLOR": "1",
        }
    )
    if base_url:
        env["GELBESEITEN_BASE_URL"] = base_url
    if extra:
        env.update(extra)
    return env


def cli_command(args: list[str]) -> list[str]:
    return [sys.executable, "-m", "gelbeseiten", *args]


def _run_pty(cmd: list[str], env: dict, timeout: float) -> SimpleNamespace:
    master, slave = pty.openpty()
    proc = subprocess.Popen(
        cmd,
        env=env,
        cwd=str(REPO),
        stdin=slave,
        stdout=slave,
        stderr=slave,
        close_fds=True,
    )
    os.close(slave)
    chunks: list[bytes] = []
    deadline = time.monotonic() + timeout
    try:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                proc.kill()
                break
            ready, _, _ = select.select([master], [], [], min(remaining, 0.5))
            if ready:
                try:
                    data = os.read(master, 65536)
                except OSError:
                    break
                if not data:
                    break
                chunks.append(data)
            elif proc.poll() is not None:
                while True:
                    try:
                        data = os.read(master, 65536)
                    except OSError:
                        break
                    if not data:
                        break
                    chunks.append(data)
                break
    finally:
        try:
            rc = proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            rc = proc.wait()
        os.close(master)
    return SimpleNamespace(
        returncode=rc,
        stdout=b"".join(chunks).decode("utf-8", "replace"),
        stderr="",
    )


def run_cli(args: list[str], env: dict, tty: bool = False, timeout: float = 40) -> SimpleNamespace:
    cmd = cli_command(args)
    if tty:
        return _run_pty(cmd, env, timeout)
    return subprocess.run(
        cmd,
        env=env,
        cwd=str(REPO),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout,
    )


def clean(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def parse_json(text: str) -> dict:
    """Genau ein JSON-Objekt aus stdout."""
    payload = clean(text).strip()
    assert payload, "keine Ausgabe auf stdout"
    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        # Notfalls ab der ersten JSON-Zeile parsen, aber nur wenn genau ein Objekt endet.
        start = payload.find("{")
        assert start >= 0, f"kein JSON gefunden: {payload[:200]!r}"
        data = json.loads(payload[start:])
    assert isinstance(data, dict), f"JSON ist kein Objekt: {type(data).__name__}"
    return data


def assert_no_traceback(result: SimpleNamespace) -> None:
    assert "Traceback (most recent call last)" not in clean(result.stdout + result.stderr)
