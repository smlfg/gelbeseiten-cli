"""Filter vor Limit über mindestens zwei Seiten.

Die Fixtures ``filter_page1.html`` (6 Treffer, 16 gesamt) und
``ajaxsuche_filter_page2.json`` (echtes ``ajaxsuche``-JSON-Gerüst, Seite 2 mit
10 Treffern) sind so gebaut, dass auf Seite 1 weniger als N Treffer zum Filter
passen. ``--limit 4`` muss deshalb Seite 2 nachladen, ohne dass ein Treffer den
Filter verletzt.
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
FILTER_PAGE = "/branchen/zahnarzt/filterstadt"

ROUTES = [
    Route("GET", FILTER_PAGE, f"{FIXTURES}/filter_page1.html", 200, "text/html"),
    Route(
        "POST",
        "/ajaxsuche",
        f"{FIXTURES}/ajaxsuche_filter_page2.json",
        200,
        "application/json; charset=utf-8",
    ),
]

FILTER = {
    "offen": (
        ["--offen"],
        lambda treffer: all(item.get("geoeffnet") is True for item in treffer),
    ),
    "min-sterne": (
        ["--min-sterne", "4"],
        lambda treffer: all(
            item.get("bewertung") is not None and item["bewertung"] >= 4.0
            for item in treffer
        ),
    ),
    "stadtteil": (
        ["--stadtteil", "Mitte"],
        lambda treffer: all(
            "Mitte" in str(item.get("stadtteil") or "") for item in treffer
        ),
    ),
}


def _run(args: list[str]):
    home = make_home()
    with FakeServer(spec_with(list(ROUTES)), REPO) as server:
        env = cli_env(home, server.base_url)
        result = run_cli(args, env)
        posts = [rec for rec in server.requests if rec.method == "POST" and rec.path == "/ajaxsuche"]
    return result, posts


@pytest.mark.parametrize("name", sorted(FILTER))
def test_filter_vor_limit_laedt_seite2(name):
    flags, predicate = FILTER[name]
    args = ["suche", "Zahnarzt", "Filterstadt", *flags, "--limit", "4", "--json"]
    result, posts = _run(args)
    assert result.returncode == 0, result.stdout
    assert_no_traceback(result)
    data = parse_json(result.stdout)
    treffer = data["treffer"]
    assert data["anzahl"] == 4, data
    assert len(treffer) == 4, data
    assert predicate(treffer), treffer
    assert posts, "Seite 2 wurde nicht über /ajaxsuche nachgeladen (Filter vor Limit)"


def test_limit_groesser_als_seite1_ohne_filter_eindeutig():
    result, posts = _run(
        ["suche", "Zahnarzt", "Filterstadt", "--limit", "8", "--json"]
    )
    assert result.returncode == 0, result.stdout
    assert_no_traceback(result)
    data = parse_json(result.stdout)
    treffer = data["treffer"]
    assert data["anzahl"] == 8, data
    assert len({item["name"] for item in treffer}) == 8, treffer
    assert posts, "Seite 2 wurde ohne Filter nicht nachgeladen"


def test_ungueltiger_filterwert_ist_usage_fehler():
    result, _ = _run(["suche", "Zahnarzt", "Filterstadt", "--min-sterne", "9", "--json"])
    assert result.returncode == 2, result.stdout
    assert_no_traceback(result)
    data = parse_json(result.stdout)
    assert data.get("anzahl") != 0, data
    assert data.get("naechster_schritt"), data
