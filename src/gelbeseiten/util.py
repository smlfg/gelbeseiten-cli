"""Kleine Helfer: Normalisierung, Formatierung, URLs, Dateirechte."""

from __future__ import annotations

import base64
import binascii
import re
import unicodedata
from urllib.parse import quote, urlsplit

REPO_URL = "https://github.com/smlfg/gelbeseiten-cli"


def norm_variants(text: str) -> set[str]:
    """Normalisierte Varianten eines Begriffs (Umlaute, ß, Satzzeichen)."""
    lowered = (text or "").strip().lower().replace("ß", "ss")
    expanded = (
        lowered.replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
    )
    plain = unicodedata.normalize("NFKD", lowered)
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch))
    plain = plain.replace("ä", "a").replace("ö", "o").replace("ü", "u")

    def clean(value: str) -> str:
        return re.sub(r"[^a-z0-9]+", "", value)

    return {value for value in (clean(lowered), clean(expanded), clean(plain)) if value}


def norm(text: str) -> str:
    """Eine einzige, robuste Normalform (für Gleichheit/Prefixe)."""
    variants = norm_variants(text)
    return sorted(variants, key=lambda value: (-len(value), value))[0] if variants else ""


def prettify_slug(slug: str) -> str:
    words = re.split(r"[-_]+", slug.strip())
    return " ".join(word[:1].upper() + word[1:] for word in words if word)


def slug_to_path(slug: str) -> str:
    return quote(slug, safe="")


def url_to_path(location: str, base_url: str) -> str:
    """Location (absolut oder relativ) auf einen Pfad der Basis-URL bringen."""
    if not location:
        return ""
    if location.startswith("//"):
        parts = urlsplit(location)
    elif location.startswith("http://") or location.startswith("https://"):
        parts = urlsplit(location)
    else:
        return location if location.startswith("/") else "/" + location
    path = parts.path or "/"
    if parts.query:
        path = f"{path}?{parts.query}"
    return path


def decode_base64_url(value: str | None) -> str | None:
    if not value:
        return None
    try:
        padded = value + "=" * (-len(value) % 4)
        return base64.b64decode(padded).decode("utf-8")
    except (ValueError, UnicodeDecodeError, binascii.Error):
        return None


def format_rating(value: float | None) -> str:
    if value is None:
        return ""
    return f"{value:.1f}".replace(".", ",")


def parse_int(text: str | None) -> int | None:
    if not text:
        return None
    match = re.search(r"\d[\d.]*", text)
    if not match:
        return None
    try:
        return int(match.group(0).replace(".", ""))
    except ValueError:
        return None


def parse_rating(text: str | None) -> float | None:
    if not text:
        return None
    match = re.search(r"\d+(?:[.,]\d+)?", text)
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", "."))
    except ValueError:
        return None


def plural_entries(count: int) -> str:
    return "Eintrag" if count == 1 else "Einträge"
