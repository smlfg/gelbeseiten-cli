"""``--json`` gilt vor und nach dem Unterkommando, auch im TTY.

Für jedes Unterkommando werden beide Stellungen
(``gelbeseiten --json <cmd> …`` und ``gelbeseiten <cmd> … --json``) gegen den
Fake-Server geprüft; zusätzlich läuft je Unterkommando ein Aufruf im
Pseudo-Terminal (pty). Jeder Aufruf liefert genau ein parsebares JSON-Objekt.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from support import (  # noqa: E402
    REPO,
    FakeServer,
    assert_no_traceback,
    cli_env,
    make_home,
    parse_json,
    run_cli,
    spec_with,
)

CASES = {
    "suche": (["suche", "Zahnarzt", "Heilbronn"], None),
    "zeige": (["zeige", "1"], ["suche", "Zahnarzt", "Heilbronn"]),
    "vcard": (["vcard", "1"], ["suche", "Zahnarzt", "Heilbronn"]),
    "watch": (["watch", "Zahnarzt", "Heilbronn"], None),
    "branchen": (["branchen", "zahn"], None),
    "config": (["config", "ort", "Heilbronn"], None),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_json_vor_und_nach_dem_unterkommando_und_im_pty(name):
    args, setup = CASES[name]
    home = make_home()
    with FakeServer(spec_with(), REPO) as server:
        env = cli_env(home, server.base_url)
        if setup:
            warmup = run_cli(setup, env)
            assert warmup.returncode == 0, warmup.stdout

        before = run_cli(["--json", *args], env)
        after = run_cli([*args, "--json"], env)
        in_pty = run_cli(["--json", *args], env, tty=True)

    for label, result in (("vor", before), ("nach", after), ("pty", in_pty)):
        assert result.returncode == 0, f"{label}: {result.stdout}{result.stderr}"
        assert_no_traceback(result)
        data = parse_json(result.stdout)
        assert isinstance(data, dict), (label, data)
