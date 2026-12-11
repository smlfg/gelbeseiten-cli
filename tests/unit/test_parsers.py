from __future__ import annotations

import gzip
from pathlib import Path

from gelbeseiten.parsers import (
    branch_slugs_from_locs,
    list_failure,
    parse_ajax,
    parse_detail,
    parse_list,
    parse_sitemap_locs,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "ux"


def read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_list_zahnarzt_heilbronn():
    page = parse_list(read("branchen_zahnarzt_heilbronn.html"))
    assert page.total == 6
    assert len(page.hits) == 6
    first = page.hits[0]
    assert first["name"] == "Zahnarztpraxis am Marktplatz"
    assert first["adresse"] == "Marktplatz 1, 74072 Heilbronn"
    assert first["stadtteil"] == "Mitte"
    assert first["telefon"] == "07131 1234501"
    assert first["webseite"] == "https://praxis-marktplatz.example.invalid"
    assert first["bewertung"] == 4.8
    assert first["bewertungen"] == 24
    assert first["geoeffnet"] is True
    assert first["schliesst"] == "18:00"
    assert first["uuid"] == "11111111-1111-4111-8111-111111111111"
    assert page.next_form is not None
    assert page.next_form["position"] == "51"


def test_list_filter_page_liefert_pagination():
    page = parse_list(read("filter_page1.html"))
    assert page.total == 16
    assert len(page.hits) == 6
    assert page.next_form is not None
    assert page.next_form["position"] == "7"
    assert page.hits[2]["geoeffnet"] is False


def test_list_echte_leere_trefferliste_ist_kein_fehler():
    page = parse_list(read("leer.html"))
    assert page.total == 0
    assert page.hits == []
    assert list_failure(page) is None


def test_list_quellhinweis_ist_fehler():
    page = parse_list(read("hinweis_zu_viele_treffer.html"))
    assert page.hits == []
    assert list_failure(page) is not None


def test_ajax_filter_page2():
    import json

    payload = json.loads(read("ajaxsuche_filter_page2.json"))
    page = parse_ajax(payload)
    assert page.total == 16
    assert len(page.hits) == 10
    assert page.hits[0]["name"] == "Filter Seite2 Eins"
    assert page.hits[0]["bewertung"] == 4.6
    assert page.next_form is None


def test_ajax_echte_seite2():
    import json

    payload = json.loads(read("ajaxsuche_seite2.json"))
    page = parse_ajax(payload)
    assert page.total == 154
    assert len(page.hits) == 10
    assert page.hits[0]["uuid"] == "33333333-3333-4333-8333-000000000001"


def test_detail_zahnarzt():
    detail = parse_detail(read("gsbiz_zahnarzt_marktplatz.html"))
    assert detail.name == "Zahnarztpraxis am Marktplatz"
    assert detail.adresse == "Marktplatz 1, 74072 Heilbronn"
    assert detail.telefon == "07131 1234501"
    assert detail.webseite == "https://praxis-marktplatz.example.invalid"
    assert detail.bewertung == 4.8
    assert detail.bewertungen == 24
    assert detail.oeffnungszeiten["Montag"] == "08:00–18:00"
    assert detail.oeffnungszeiten["Mittwoch"] == "08:00–12:00"
    assert detail.oeffnungszeiten["Sonntag"] == "Geschlossen"
    assert detail.branchen == ["Zahnärzte"]
    assert detail.uuid == "11111111-1111-4111-8111-111111111111"


def test_detail_24_stunden():
    detail = parse_detail(read("gsbiz_schluesseldienst_blitz.html"))
    assert detail.name == "Schlüsseldienst Blitz"
    assert detail.oeffnungszeiten["Montag"] == "00:00–24:00"


def test_detail_24h_service_ohne_wochentagsraster():
    detail = parse_detail(read("gsbiz_24h_service.html"))
    assert detail.name == "Beispiel 24h Dienst"
    assert detail.oeffnungszeiten == {"Täglich": "24h Service"}


def test_sitemap_index_und_branchen():
    locs = parse_sitemap_locs((FIXTURES / "sitemap.xml").read_bytes())
    assert any("Branche.Branchen.xml" in loc for loc in locs)
    branch_locs = parse_sitemap_locs((FIXTURES / "branchen_sitemap.xml").read_bytes())
    slugs = branch_slugs_from_locs(branch_locs)
    assert "zahnarzt" in slugs
    assert "schlüsseldienst" in slugs
    assert "pizzerien" in slugs


def test_sitemap_gzip():
    data = gzip.compress((FIXTURES / "branchen_sitemap.xml").read_bytes())
    locs = parse_sitemap_locs(data)
    assert "zahnarzt" in branch_slugs_from_locs(locs)
