"""Fehlerpfade: „nicht gefunden“ hat viele Gesichter (404, 410, 302, 200 falsch).

Jeder Befehl mit Kennung/Detailabruf wird gegen den Fake-Server geprüft. Das
Tool muss jeweils mit Exit 1 und „nicht gefunden“ plus nächstem Schritt
antworten – nie mit Exit 0, nie mit einer leeren Trefferliste, nie mit einem
Traceback. Ein 200 mit falschem Inhaltstyp (text/html statt JSON auf der
Folgeseite, application/json statt HTML im Detail) zählt ebenfalls als
„nicht gefunden“.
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
DETAIL_UUID = "/gsbiz/11111111-1111-4111-8111-111111111111"
LIST_PLACE = "/branchen/zahnarzt/fehlort"
FILTER_PAGE = "/branchen/zahnarzt/filterstadt"

FORMS = {
    "404": Route("GET", LIST_PLACE, f"{FIXTURES}/fehler_404.html", 404, "text/html"),
    "410": Route("GET", LIST_PLACE, f"{FIXTURES}/fehler_410.html", 410, "text/html"),
    "302": Route("GET", LIST_PLACE, f"{FIXTURES}/fehler_redirect.html", 302, "text/html"),
    "200": Route("GET", LIST_PLACE, f"{FIXTURES}/fehler_404.html", 200, "application/json"),
}

DETAIL_FORMS = {
    "404": Route("GET", DETAIL_UUID, f"{FIXTURES}/fehler_404.html", 404, "text/html"),
    "410": Route("GET", DETAIL_UUID, f"{FIXTURES}/fehler_410.html", 410, "text/html"),
    "302": Route("GET", DETAIL_UUID, f"{FIXTURES}/fehler_redirect.html", 302, "text/html"),
    # Detailseite ist HTML; application/json ist hier der falsche Inhaltstyp.
    "200": Route("GET", DETAIL_UUID, f"{FIXTURES}/fehler_404.html", 200, "application/json"),
}


def _assert_not_found(result, data):
    assert result.returncode == 1, result.stdout
    assert_no_traceback(result)
    text = str(data.get("fehler", "")).lower()
    assert "nicht gefunden" in text, data
    assert data.get("naechster_schritt"), data


@pytest.mark.parametrize("form", sorted(FORMS))
def test_suche_unbekannter_ort(form):
    home = make_home()
    with FakeServer(spec_with([FORMS[form]]), REPO) as server:
        env = cli_env(home, server.base_url)
        result = run_cli(["suche", "Zahnarzt", "fehlort", "--json"], env)
    data = parse_json(result.stdout)
    _assert_not_found(result, data)


@pytest.mark.parametrize("command", ["zeige", "vcard"])
@pytest.mark.parametrize("form", sorted(DETAIL_FORMS))
def test_detail_unbekannte_kennung(command, form):
    home = make_home()
    with FakeServer(spec_with([DETAIL_FORMS[form]]), REPO) as server:
        env = cli_env(home, server.base_url)
        search = run_cli(["suche", "Zahnarzt", "Heilbronn", "--json"], env)
        assert search.returncode == 0, search.stdout
        result = run_cli([command, "1", "--json"], env)
    data = parse_json(result.stdout)
    _assert_not_found(result, data)


def test_ajaxseite_falscher_inhaltstyp_text_html():
    """200 mit text/html statt JSON auf der Folgeseite ist kein Erfolg."""
    home = make_home()
    routes = [
        Route("GET", FILTER_PAGE, f"{FIXTURES}/filter_page1.html", 200, "text/html"),
        Route("POST", "/ajaxsuche", f"{FIXTURES}/leer.html", 200, "text/html"),
    ]
    with FakeServer(spec_with(routes), REPO) as server:
        env = cli_env(home, server.base_url)
        result = run_cli(
            ["suche", "Zahnarzt", "Filterstadt", "--limit", "8", "--json"], env
        )
    assert result.returncode == 1, result.stdout
    assert_no_traceback(result)
    data = parse_json(result.stdout)
    assert "nicht gefunden" in str(data.get("fehler", "")).lower(), data
    assert data.get("anzahl") != 0, data


def test_unbekannte_branche_exit2_mit_vorschlaegen():
    home = make_home()
    routes = [
        Route(
            "GET",
            "/branchen/quatschxyzding/heilbronn",
            f"{FIXTURES}/fehler_redirect.html",
            302,
            "text/html",
        )
    ]
    with FakeServer(spec_with(routes), REPO) as server:
        env = cli_env(home, server.base_url)
        result = run_cli(["suche", "quatschxyzding", "Heilbronn", "--json"], env)
    assert result.returncode == 2, result.stdout
    assert_no_traceback(result)
    data = parse_json(result.stdout)
    assert data.get("naechster_schritt"), data
    assert "branchen" in str(data.get("naechster_schritt", "")).lower(), data
