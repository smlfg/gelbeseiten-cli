"""HTML-/JSON-/XML-Parser für die erlaubten Gelbe-Seiten-Routen."""

from __future__ import annotations

import gzip
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup

from .errors import SourceError
from .util import (
    decode_base64_url,
    parse_int,
    parse_rating,
)

WEEKDAYS = [
    "Montag",
    "Dienstag",
    "Mittwoch",
    "Donnerstag",
    "Freitag",
    "Samstag",
    "Sonntag",
]

_TOO_MANY = ("zu viele treffer", "suche einschränken", "suche einschraenken")
_NO_HITS = (
    "keine passenden einträge",
    "keine passenden eintraege",
    "0 treffer",
    "keine treffer",
)


@dataclass
class ListPage:
    total: int | None
    hits: list[dict] = field(default_factory=list)
    next_form: dict[str, str] | None = None
    body_text: str = ""


@dataclass
class DetailPage:
    name: str = ""
    adresse: str = ""
    telefon: str = ""
    webseite: str = ""
    bewertung: float | None = None
    bewertungen: int | None = None
    oeffnungszeiten: dict[str, str] = field(default_factory=dict)
    branchen: list[str] = field(default_factory=list)
    uuid: str = ""


def _text(node) -> str:  # noqa: ANN001 - bs4 Element
    if node is None:
        return ""
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip()


def _article_uuid(article) -> str:  # noqa: ANN001
    value = (article.get("data-realid") or "").strip()
    if value:
        return value
    link = article.select_one("a[href*='/gsbiz/']")
    if link is not None:
        match = re.search(r"/gsbiz/([^/?#]+)", link.get("href", ""))
        if match:
            return unquote(match.group(1))
    match = re.search(r"/gsbiz/([^/?#\"']+)", str(article))
    return unquote(match.group(1)) if match else ""


def _parse_address_text(container) -> tuple[str, str, str | None]:  # noqa: ANN001
    """Liefert (Straße, PLZ+Ort, Stadtteil) aus einer kompakten Adresse."""
    if container is None:
        return "", "", None
    for extra in container.select(".mod-AdresseKompakt__entfernung"):
        extra.extract()
    district = None
    match = re.search(r"\(([^)]+)\)", _text(container))
    if match:
        district = match.group(1).strip()
    full = re.sub(r"\([^)]*\)", "", _text(container))
    ort_node = container.select_one(".mod-AdresseKompakt__adress__ort")
    ort = _text(ort_node) if ort_node is not None else ""
    if not ort:
        match = re.search(r"(\d{5}\s+[^,]+)", full)
        if match:
            ort = match.group(1).strip()
    zipcity = ""
    if ort:
        match = re.search(r"(\d{5})\s+(.+)", ort)
        if match:
            zipcity = f"{match.group(1)} {match.group(2).strip()}"
    street = ""
    if zipcity and zipcity in full:
        street = full.split(zipcity, 1)[0].strip(" ,")
    else:
        match = re.match(r"^(.*?),\s*(\d{5}\s+.+)$", full)
        if match:
            street = match.group(1).strip(" ,")
            if not zipcity:
                zipcity = match.group(2).strip()
        else:
            street = full.strip(" ,")
    street = re.sub(r"\s+,", ",", street).strip()
    return street, zipcity, district


def _parse_article(article) -> dict:  # noqa: ANN001
    name = _text(article.select_one(".mod-Treffer__name"))
    street, zipcity, district = _parse_address_text(
        article.select_one(".mod-AdresseKompakt__adress-text")
        or article.select_one("address.mod-AdresseKompakt")
        or article.select_one("address")
    )
    adresse = ", ".join(part for part in (street, zipcity) if part)

    phone_node = article.select_one(
        ".mod-TelefonnummerKompakt__phoneNumber"
    ) or article.select_one(".mod-TelefonnummerKompakt")
    telefon = _text(phone_node)

    webseite = ""
    link_node = article.select_one("[data-webseitelink]") or article.select_one(
        "[data-webseiteLink]"
    )
    if link_node is not None:
        raw_link = link_node.get("data-webseitelink") or link_node.get(
            "data-webseiteLink"
        )
        webseite = decode_base64_url(raw_link) or ""
    if not webseite:
        for link in article.select(".mod-WebseiteKompakt a[href]"):
            href = (link.get("href") or "").strip()
            if href.startswith("http"):
                webseite = href
                break

    rating_node = article.select_one(".mod-BewertungKompakt__number")
    rating = parse_rating(_text(rating_node)) if rating_node is not None else None
    count_node = article.select_one(".mod-BewertungKompakt__text")
    count_text = _text(count_node) if count_node is not None else ""
    if not count_text:
        for node in article.select(".data-bewertungen"):
            if "Bewertung" in _text(node):
                count_text = _text(node)
                break
    count = parse_int(count_text) if "bewertung" in count_text.lower() else None

    open_state: bool | None = None
    if article.select_one('[class*="zustandsinfo--geoeffnet"]') is not None:
        open_state = True
    elif article.select_one('[class*="zustandsinfo--geschlossen"]') is not None:
        open_state = False

    opening_text = _text(article.select_one(".oeffnungszeitKompakt"))
    closes = None
    match = re.search(r"schlie(?:ß|ss)t um (\d{1,2}:\d{2})", opening_text, re.I)
    if match:
        closes = match.group(1)
    hinweis = ""
    if "24 stunden" in opening_text.lower():
        hinweis = "24 Stunden Service"
    elif "öffnet um" in opening_text.lower() or "oeffnet um" in opening_text.lower():
        match = re.search(r"(öffnet|oeffnet) um (\d{1,2}:\d{2})", opening_text, re.I)
        if match:
            hinweis = f"öffnet um {match.group(2)}"

    return {
        "name": name,
        "adresse": adresse,
        "stadtteil": district,
        "telefon": telefon,
        "webseite": webseite or None,
        "bewertung": rating,
        "bewertungen": count,
        "geoeffnet": open_state,
        "schliesst": closes,
        "uuid": _article_uuid(article),
        "hinweis": hinweis,
    }


def _parse_total(soup: BeautifulSoup) -> int | None:
    for element_id in ("mod-TrefferlisteInfo", "loadMoreGesamtzahl"):
        node = soup.find(id=element_id)
        value = parse_int(_text(node))
        if value is not None:
            return value
    headline = soup.select_one(".mod-TrefferlisteInfo__headline")
    if headline is not None:
        match = re.search(r"(\d[\d.]*)\s*Treffer", _text(headline), re.I)
        if match:
            return int(match.group(1).replace(".", ""))
    return None


def _parse_next_form(soup: BeautifulSoup) -> dict[str, str] | None:
    form = soup.select_one("form#mod-LoadMore") or soup.find(
        "form", action=re.compile(r"/ajaxsuche")
    )
    if form is None:
        return None
    values: dict[str, str] = {}
    for field in form.select("input[name]"):
        values[field.get("name", "")] = field.get("value", "")
    if "position" not in values:
        return None
    return values


def parse_list(html: str) -> ListPage:
    soup = BeautifulSoup(html or "", "html.parser")
    hits = [_parse_article(article) for article in soup.select("article.mod-Treffer")]
    hits = [hit for hit in hits if hit.get("name")]
    return ListPage(
        total=_parse_total(soup),
        hits=hits,
        next_form=_parse_next_form(soup),
        body_text=_text(soup)[:4000],
    )


def list_failure(page: ListPage) -> str | None:
    """Gibt bei einem Quellhinweis statt Treffern den Fehlertext zurück."""
    text = (page.body_text or "").lower()
    if page.total and page.hits:
        return None
    if any(token in text for token in _TOO_MANY):
        return "Die Quelle meldet zu viele Treffer und verlangt eine engere Suche."
    if page.hits:
        return None
    if (page.total == 0) or any(token in text for token in _NO_HITS):
        return None
    return "Die Antwort enthält keine Trefferliste und keinen Hinweis auf null Treffer."


def parse_ajax(payload: dict) -> ListPage:
    if not isinstance(payload, dict):
        raise SourceError(
            "Die Folgeseite ist kein JSON-Objekt.",
            "Erneut suchen; bei Wiederholung gelbeseiten branchen PRÜFEN.",
        )
    fragment = payload.get("html")
    if not isinstance(fragment, str):
        raise SourceError(
            "Die Folgeseite enthält kein HTML.",
            "Erneut suchen; bei Wiederholung gelbeseiten branchen PRÜFEN.",
        )
    page = parse_list(fragment)
    total = parse_int(str(payload.get("gesamtanzahlTreffer") or ""))
    if total is None:
        total = parse_int(str(payload.get("anzahlTreffer") or ""))
    if total is not None:
        page.total = total
    more = parse_int(str(payload.get("anzahlMehrTreffer") or "")) or 0
    if more <= 0:
        page.next_form = None
    return page


def _detail_rating(soup: BeautifulSoup) -> tuple[float | None, int | None]:
    scope = soup.select_one(".mod-TeilnehmerKopf__bewertungen") or soup.select_one(
        ".mod-Bewertungen"
    )
    text = _text(scope)
    rating = parse_rating(text)
    count = None
    match = re.search(r"(\d[\d.]*)\s*Bewertung", text, re.I)
    if match:
        count = int(match.group(1).replace(".", ""))
    if rating is not None and rating > 5:
        rating = None
    return rating, count


def parse_detail(html: str) -> DetailPage:
    soup = BeautifulSoup(html or "", "html.parser")
    body = soup.find("body")
    uuid = (body.get("data-realid") if body is not None else "") or ""

    name = _text(soup.select_one("h1.mod-TeilnehmerKopf__name"))
    if not name:
        name = _text(soup.select_one(".mod-Kontaktdaten .gc-text--h2"))

    address_node = soup.select_one("#kontaktdaten .adresse-text")
    if address_node is None:
        address_node = soup.select_one("#kontaktdaten address")
    adresse = _text(address_node)

    telefon = ""
    phone_node = soup.select_one("[data-role='telefonnummer']")
    if phone_node is not None:
        telefon = (phone_node.get("data-suffix") or "").strip() or _text(phone_node)
    if not telefon:
        tel_link = soup.select_one("#kontaktdaten a[href^='tel:']")
        telefon = _text(tel_link)

    webseite = ""
    for link in soup.select("#kontaktdaten a[href]"):
        href = (link.get("href") or "").strip()
        if href.startswith("http://") or href.startswith("https://"):
            webseite = href
            break

    rating, count = _detail_rating(soup)

    oeffnungszeiten: dict[str, str] = {}
    notes: list[str] = []
    container = soup.select_one(".mod-Oeffnungszeiten__container")
    if container is not None:
        for block in container.find_all("div", recursive=False):
            tag = _text(block.select_one(".mod-Oeffnungszeiten__tag"))
            if not tag:
                note = _text(block)
                if note and note not in notes:
                    notes.append(note)
                continue
            times = [
                _text(node)
                for node in block.select(".mod-Oeffnungszeiten__zeit")
                if _text(node)
            ]
            oeffnungszeiten[tag] = ", ".join(times) if times else "Geschlossen"
    if not oeffnungszeiten and notes:
        joined = ", ".join(notes)
        if re.search(r"24\s*h", joined, re.I) or "rund um die uhr" in joined.lower():
            oeffnungszeiten["Täglich"] = joined
        else:
            oeffnungszeiten["Hinweis"] = joined

    branchen: list[str] = []
    for selector in (
        ".mod-TeilnehmerKopf__branchen span",
        "#branchen_und_stichworte .mod-Branchen",
    ):
        for node in soup.select(selector):
            value = _text(node)
            if value and value not in branchen:
                branchen.append(value)
    if not branchen:
        for node in soup.select(".mod-Branchen__content"):
            value = _text(node)
            if value and value not in branchen:
                branchen.append(value)

    return DetailPage(
        name=name,
        adresse=adresse,
        telefon=telefon,
        webseite=webseite,
        bewertung=rating,
        bewertungen=count,
        oeffnungszeiten=oeffnungszeiten,
        branchen=branchen,
        uuid=uuid,
    )


def _xml_root(data: bytes) -> ET.Element:
    if data[:2] == b"\x1f\x8b":
        try:
            data = gzip.decompress(data)
        except OSError as exc:
            raise SourceError(
                "Die Sitemap ließ sich nicht entpacken.",
                "Später erneut versuchen; bei Wiederholung gelbeseiten branchen STICHWORT.",
            ) from exc
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise SourceError(
            "Die Sitemap ist kein gültiges XML.",
            "Später erneut versuchen; bei Wiederholung gelbeseiten branchen STICHWORT.",
        ) from exc


def parse_sitemap_locs(data: bytes) -> list[str]:
    root = _xml_root(data)
    locs: list[str] = []
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] != "loc":
            continue
        value = (element.text or "").strip()
        if value:
            locs.append(value)
    return locs


def branch_slugs_from_locs(locs: list[str]) -> list[str]:
    slugs: list[str] = []
    for loc in locs:
        path = urlsplit(loc).path
        match = re.search(r"/branche/([^/]+)/?$", path)
        if not match:
            continue
        slug = unquote(match.group(1)).strip()
        if slug and slug not in slugs:
            slugs.append(slug)
    return slugs
