"""Branchenkatalog aus der Sitemap und tippfehlertolerante Auflösung."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from .client import Client
from .errors import SourceError, UsageError
from .parsers import branch_slugs_from_locs, parse_sitemap_locs
from .util import norm, norm_variants, prettify_slug, url_to_path

SITEMAP_PATH = "/branchenbuch/sitemap.xml"

_RAW_ALIASES = {
    "zahnarzt": "zahnarzt",
    "zahnärzte": "zahnarzt",
    "zahnaerzte": "zahnarzt",
    "zahnarzte": "zahnarzt",
    "zahnärztin": "zahnarzt",
    "dentist": "zahnarzt",
    "dentisten": "zahnarzt",
    "schlüsseldienst": "schlüsseldienst",
    "schluesseldienst": "schlüsseldienst",
    "schlüsseldienste": "schlüsseldienst",
    "schluesseldienste": "schlüsseldienst",
    "schlosser": "schlüsseldienst",
    "pizzeria": "pizzerien",
    "pizzerias": "pizzerien",
    "pizzen": "pizzerien",
    "pizza": "pizzerien",
    "friseur": "friseur",
    "friseure": "friseur",
    "friseurin": "friseur",
    "friseusen": "friseur",
    "museum": "museum",
    "museen": "museum",
    "bibliothek": "bibliothek",
    "bibliotheken": "bibliothek",
    "bücherei": "bibliothek",
    "buecherei": "bibliothek",
}

ALIASES: dict[str, str] = {}
for _alias, _slug in _RAW_ALIASES.items():
    for _variant in norm_variants(_alias):
        ALIASES[_variant] = _slug


def load_branches(client: Client) -> list[str]:
    index = client.get(SITEMAP_PATH)
    if index.status in {404, 410}:
        return []
    if index.status == 429 or index.status >= 500:
        raise SourceError(
            f"Branchen-Sitemap nicht erreichbar (HTTP {index.status}).",
            "Später erneut versuchen; bei Wiederholung gelbeseiten branchen STICHWORT.",
        )
    if index.status != 200:
        return []
    locs = parse_sitemap_locs(index.body)
    slugs: list[str] = list(branch_slugs_from_locs(locs))
    for loc in locs:
        if "/branche/" in loc:
            continue
        filename = loc.rsplit("/", 1)[-1]
        if not filename.startswith("Branche.Branchen"):
            continue
        path = url_to_path(loc, client.base_url)
        if not path:
            continue
        try:
            sub = client.get(path)
        except SourceError:
            continue
        if sub.status != 200:
            continue
        try:
            sub_locs = parse_sitemap_locs(sub.body)
        except SourceError:
            continue
        for slug in branch_slugs_from_locs(sub_locs):
            if slug not in slugs:
                slugs.append(slug)
    return slugs


def fallback_slug(term: str) -> str:
    """Ohne Sitemap: bekannten Alias oder den Begriff selbst als Slug nutzen."""
    variants = norm_variants(term)
    for variant in variants:
        target = ALIASES.get(variant)
        if target:
            return target
    cleaned = re.sub(r"\s+", "-", (term or "").strip().lower())
    return cleaned


FUZZY_RATIO = 0.85


def _score(query_variants: set[str], slug: str) -> int:
    slug_variants = norm_variants(slug)
    score = 0
    if query_variants & slug_variants:
        score = max(score, 100)
    for query in query_variants:
        for candidate in slug_variants:
            if len(query) >= 4 and (
                candidate.startswith(query) or query.startswith(candidate)
            ):
                score = max(score, 80 - min(20, abs(len(query) - len(candidate))))
            ratio = SequenceMatcher(None, query, candidate).ratio()
            if ratio >= FUZZY_RATIO:
                score = max(score, int(ratio * 60))
    return score


def resolve_branch(term: str, slugs: list[str]) -> str | None:
    variants = norm_variants(term)
    for variant in variants:
        target = ALIASES.get(variant)
        if target and target in slugs:
            return target
    best: str | None = None
    best_score = 0
    for slug in slugs:
        score = _score(variants, slug)
        if score > best_score:
            best = slug
            best_score = score
    if best is not None and best_score >= 45:
        return best
    return None


def suggest_branches(term: str, slugs: list[str], limit: int = 6) -> list[str]:
    variants = norm_variants(term)
    ranked = sorted(
        ((_score(variants, slug), slug) for slug in slugs),
        key=lambda item: (-item[0], item[1]),
    )
    meaningful = [slug for score, slug in ranked if score >= 20]
    chosen = meaningful[:limit] if meaningful else sorted(slugs)[:limit]
    return [prettify_slug(slug) for slug in chosen]


def branch_or_fail(term: str, slugs: list[str]) -> str:
    slug = resolve_branch(term, slugs)
    if slug:
        return slug
    if not slugs:
        fallback = fallback_slug(term)
        if fallback:
            return fallback
    examples = suggest_branches(term, slugs)
    hint = ", ".join(examples) if examples else "z. B. Zahnarzt"
    raise UsageError(
        f"Unbekannte Branche: {term!r}. Ähnliche Branchen: {hint}.",
        f"gelbeseiten branchen {term}",
    )


def matching_branches(term: str, slugs: list[str]) -> list[str]:
    variants = norm_variants(term)
    alias_targets = {ALIASES[v] for v in variants if v in ALIASES}
    matches = []
    for slug in slugs:
        if slug in alias_targets or _score(variants, slug) >= 45:
            matches.append(slug)
        elif any(
            query and query in norm_variants(slug) for query in variants
        ):
            matches.append(slug)
    return sorted(set(matches), key=prettify_slug)


def display_name(slug: str) -> str:
    return prettify_slug(slug)
