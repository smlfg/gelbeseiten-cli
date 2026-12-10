"""Akzeptanztests: je ``ux-session`` aus docs/UX.md ein Subprozess-Lauf.

Die Sitzungen werden im Pseudo-Terminal ausgeführt, damit die für Menschen
lesbare Textausgabe geprüft wird. Der Fake-Server liefert die ``ux-routes``
(plus Sitemap, damit die Branchenauflösung offline funktioniert).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from support import (  # noqa: E402
    FakeServer,
    assert_no_traceback,
    cli_env,
    make_home,
    run_cli,
    spec_with,
)


def _session(steps: list[list[str]]):
    home = make_home()
    with FakeServer(spec_with(), REPO) as server:
        env = cli_env(home, server.base_url)
        results = [run_cli(step, env, tty=True) for step in steps]
    return results


REPO = Path(__file__).resolve().parents[2]


def test_sitzung_installation_und_zahnarztsuche():
    results = _session([["suche", "Zahnarzt", "Heilbronn", "--offen"]])
    result = results[0]
    assert result.returncode == 0, result.stdout
    assert_no_traceback(result)
    out = result.stdout
    assert "Zahnarztpraxis am Marktplatz" in out
    assert "07131 1234501" in out
    assert "geöffnet bis 18:00" in out
    assert "4 Treffer (gefiltert: geöffnet)" in out


def test_sitzung_treffer_ansehen():
    results = _session(
        [
            ["suche", "Zahnarzt", "Heilbronn", "--offen"],
            ["zeige", "1"],
        ]
    )
    search, detail = results
    assert search.returncode == 0, search.stdout
    assert detail.returncode == 0, detail.stdout
    assert_no_traceback(detail)
    out = detail.stdout
    assert "Name: Zahnarztpraxis am Marktplatz" in out
    assert "Adresse: Marktplatz 1, 74072 Heilbronn (Mitte)" in out
    assert "Telefon: 07131 1234501" in out
    assert "Webseite: https://praxis-marktplatz.example.invalid" in out
    assert "Bewertung: ★ 4,8 (24 Bewertungen)" in out
    assert "Montag: 08:00–18:00" in out
    assert "Mittwoch: 08:00–12:00" in out
    assert "Sonntag: Geschlossen" in out
    assert "Branchen: Zahnärzte" in out


def test_sitzung_gefilterte_schluesseldienst_suche():
    results = _session(
        [["suche", "Schlüsseldienst", "Stuttgart", "--min-sterne", "4", "--limit", "5"]]
    )
    result = results[0]
    assert result.returncode == 0, result.stdout
    assert_no_traceback(result)
    out = result.stdout
    assert "Schlüsseldienst Blitz" in out
    assert "Aufsperrdienst Leuchtturm" in out
    assert "5 Treffer (Limit 5)" in out
    # Bewertungslose und < 4,0 dürfen trotz Limit nicht auftauchen.
    assert "Schloss & Riegel" not in out
    assert "Schlüsseldienst ohne Bewertung" not in out


def test_sitzung_vcard_export():
    results = _session(
        [
            ["suche", "Schlüsseldienst", "Stuttgart", "--min-sterne", "4", "--limit", "5"],
            ["vcard", "1"],
        ]
    )
    search, vcard = results
    assert search.returncode == 0, search.stdout
    assert vcard.returncode == 0, vcard.stdout
    assert_no_traceback(vcard)
    lines = vcard.stdout.splitlines()
    assert "BEGIN:VCARD" in lines
    assert "VERSION:3.0" in lines
    assert "FN:Schlüsseldienst Blitz" in lines
    assert "TEL;TYPE=work,voice:0711 1234501" in lines
    assert "END:VCARD" in lines


def test_sitzung_neue_eintraege_beobachten():
    results = _session(
        [
            ["watch", "Zahnarzt", "Heilbronn"],
            ["watch", "Zahnarzt", "Heilbronn"],
        ]
    )
    first, second = results
    assert first.returncode == 0, first.stdout
    assert second.returncode == 0, second.stdout
    assert_no_traceback(first)
    assert_no_traceback(second)
    assert "Ausgangsstand gespeichert: 6 Einträge" in first.stdout
    assert "Keine neuen Einträge seit dem letzten Aufruf." in second.stdout
