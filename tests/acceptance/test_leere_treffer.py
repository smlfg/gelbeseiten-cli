"""Leere Trefferliste ist eine Behauptung.

Zwei Fälle je Such-/Listenbefehl gegen Fake-Fixtures:

(a) Die Quelle meldet ausdrücklich „keine Treffer“ → Exit 0, ``"anzahl": 0``.
(b) Ein Quellhinweis im 200-Body („zu viele Treffer“, „Suche einschränken“)
    statt Ergebnissen → Fehler-Exit ≠ 0 mit nächstem Schritt, nie
    ``"anzahl": 0``. Auch ``watch`` darf dann nicht „keine neuen“ melden.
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
from ux_spec import Route  # noqa: E402

FIXTURES = "tests/fixtures/ux"

ROUTES = [
    Route("GET", "/branchen/zahnarzt/leerstadt", f"{FIXTURES}/leer.html", 200, "text/html"),
    Route(
        "GET",
        "/branchen/zahnarzt/zuviel",
        f"{FIXTURES}/hinweis_zu_viele_treffer.html",
        200,
        "text/html",
    ),
]


def _run(args: list[str], home=None):
    home = home or make_home()
    with FakeServer(spec_with(list(ROUTES)), REPO) as server:
        env = cli_env(home, server.base_url)
        result = run_cli(args, env)
    return result


def test_suche_echte_leere_trefferliste_exit0():
    result = _run(["suche", "Zahnarzt", "leerstadt", "--json"])
    assert result.returncode == 0, result.stdout
    assert_no_traceback(result)
    data = parse_json(result.stdout)
    assert data["anzahl"] == 0, data
    assert data["treffer"] == [], data


def test_suche_quellhinweis_statt_treffer_ist_fehler():
    result = _run(["suche", "Zahnarzt", "zuviel", "--json"])
    assert result.returncode != 0, result.stdout
    assert_no_traceback(result)
    data = parse_json(result.stdout)
    assert data.get("anzahl") not in (0,), data
    text = (str(data.get("fehler", "")) + str(data.get("naechster_schritt", ""))).lower()
    assert "treffer" in text or "suche" in text, data


def test_watch_echte_leere_trefferliste_exit0():
    home = make_home()
    with FakeServer(spec_with(list(ROUTES)), REPO) as server:
        env = cli_env(home, server.base_url)
        result = run_cli(["watch", "Zahnarzt", "leerstadt", "--json"], env)
    assert result.returncode == 0, result.stdout
    assert_no_traceback(result)
    data = parse_json(result.stdout)
    assert data["anzahl"] == 0, data
    assert data.get("ausgangsstand") is True, data


def test_watch_quellhinweis_meldet_nicht_keine_neuen():
    result = _run(["watch", "Zahnarzt", "zuviel", "--json"])
    assert result.returncode != 0, result.stdout
    assert_no_traceback(result)
    transcript = result.stdout.lower()
    assert "keine neuen" not in transcript
    data = parse_json(result.stdout)
    assert data.get("anzahl") not in (0,), data
    assert data.get("naechster_schritt"), data


# Dritter Fall: ungültiger Filterwert ist kein leerer Treffer. Ein Wert
# außerhalb der festen Wertemenge/des Formats wird vor der Suche als Usage-
# Fehler (Exit 2) mit erlaubten Werten abgewiesen — nie als ``"anzahl": 0``.
INVALID_FILTER = {
    "min-sterne": ["--min-sterne", "9"],
    "sortierung": ["--sortierung", "beliebt"],
}


@pytest.mark.parametrize("name", sorted(INVALID_FILTER))
def test_ungueltiger_filterwert_exit2_nie_anzahl0(name):
    result = _run(["suche", "Zahnarzt", "leerstadt", *INVALID_FILTER[name], "--json"])
    assert result.returncode == 2, result.stdout
    assert_no_traceback(result)
    data = parse_json(result.stdout)
    assert data.get("anzahl") not in (0,), data
    step = str(data.get("naechster_schritt", "")).lower()
    assert step, data
    # Der nächste Schritt nennt die erlaubten Werte bzw. den Wertebereich.
    assert any(token in step for token in ("min-sterne", "sortierung", "erlaub", "0", "5")), data
