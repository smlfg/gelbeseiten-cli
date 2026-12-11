"""Unterkommandos: suche, zeige, vcard, watch, branchen, config."""

from __future__ import annotations

import sys
from urllib.parse import quote, urlsplit

from .branches import (
    branch_or_fail,
    display_name,
    load_branches,
    matching_branches,
)
from .client import Client, Response
from .config import (
    get_ort,
    load_last_search,
    load_watch,
    save_last_search,
    save_watch,
    set_ort,
    config_path,
)
from .errors import NotFoundError, SourceError, UsageError
from .output import emit
from .parsers import DetailPage, ListPage, list_failure, parse_ajax, parse_detail, parse_list
from .util import format_rating, norm, norm_variants, plural_entries, url_to_path

ALLOWED_SORT = ("bewertung", "name", "standard")
DEFAULT_LIMIT = 20
MAX_LIMIT = 200
WATCH_LIMIT = 50
MAX_RESULTS = 200
MAX_PAGES = 20


def _parse_limit(value) -> int:  # noqa: ANN001
    if value is None:
        return DEFAULT_LIMIT
    try:
        number = int(str(value), 10)
    except (TypeError, ValueError) as exc:
        raise UsageError(
            f"Ungültiger Wert für --limit: {value!r}.",
            "Erlaubt ist --limit 1 bis 200.",
        ) from exc
    if not 1 <= number <= MAX_LIMIT:
        raise UsageError(
            f"Ungültiger Wert für --limit: {value!r}.",
            "Erlaubt ist --limit 1 bis 200.",
        )
    return number


def _parse_min_stars(value) -> float | None:  # noqa: ANN001
    if value is None:
        return None
    try:
        number = float(str(value).replace(",", "."))
    except (TypeError, ValueError) as exc:
        raise UsageError(
            f"Ungültiger Wert für --min-sterne: {value!r}.",
            "Erlaubt ist --min-sterne 0 bis 5 (z. B. 4).",
        ) from exc
    if not 0 <= number <= 5:
        raise UsageError(
            f"Ungültiger Wert für --min-sterne: {value!r}.",
            "Erlaubt ist --min-sterne 0 bis 5 (z. B. 4).",
        )
    return number


def _parse_sort(value) -> str:  # noqa: ANN001
    if value is None:
        return "standard"
    sorting = str(value).strip().lower()
    if sorting not in ALLOWED_SORT:
        raise UsageError(
            f"Ungültiger Wert für --sortierung: {value!r}.",
            "Erlaubt ist --sortierung bewertung, name oder standard.",
        )
    return sorting


def _ort_slug(ort: str) -> str:
    return ort.strip().lower()


def _branch_path(slug: str, ort_slug: str) -> str:
    return f"/branchen/{quote(slug, safe='')}/{quote(ort_slug, safe='')}"


def _not_found(
    message: str = "Der Ort oder Eintrag wurde nicht gefunden.",
    next_step: str = "gelbeseiten branchen STICHWORT",
) -> NotFoundError:
    return NotFoundError(message, next_step)


def _branch_response(
    client: Client,
    response: Response,
    branch_term: str,
    *,
    known_branch: bool = True,
) -> Response:
    current = response
    for _ in range(6):
        if current.status not in {301, 302, 303, 307, 308}:
            break
        if not current.location:
            raise _not_found("Der Ort oder Eintrag wurde nicht gefunden.")
        target = client.resolve(current.location, current.url)
        target_path = urlsplit(target).path
        if "suche" in target_path.lower():
            if known_branch:
                raise _not_found(
                    "Der Ort wurde nicht gefunden.",
                    "Ort prüfen oder gelbeseiten config ort ORT",
                )
            raise UsageError(
                f"{branch_term!r} passt zu keiner Branche.",
                f"gelbeseiten branchen {branch_term}",
            )
        if not target_path.startswith("/branchen/"):
            raise _not_found("Der Ort oder Eintrag wurde nicht gefunden.")
        current = client.get(url_to_path(target, client.base_url))
    if current.status in {404, 410}:
        raise _not_found("Der Ort oder Eintrag wurde nicht gefunden.")
    if current.status == 429 or current.status >= 500:
        raise SourceError(
            f"gelbeseiten.de antwortet mit HTTP {current.status}.",
            "Später erneut versuchen.",
        )
    if current.status != 200:
        raise _not_found("Der Ort oder Eintrag wurde nicht gefunden.")
    if not current.is_html:
        raise _not_found("Der Ort oder Eintrag wurde nicht gefunden.")
    return current


def _list_page(
    client: Client,
    slug: str,
    ort_slug: str,
    branch_term: str,
    *,
    known_branch: bool = True,
) -> ListPage:
    response = _branch_response(
        client,
        client.get(_branch_path(slug, ort_slug)),
        branch_term,
        known_branch=known_branch,
    )
    page = parse_list(response.text)
    if not page.hits:
        failure = list_failure(page)
        if failure:
            raise SourceError(
                failure,
                "Suche eingrenzen mit --stadtteil, --min-sterne oder einem genaueren Ort.",
            )
    return page


def _fetch_ajax(client: Client, data: dict) -> ListPage:
    response = client.post("/ajaxsuche", data)
    if response.status in {404, 410}:
        raise _not_found("Die Folgeseite wurde nicht gefunden.")
    if response.status == 429 or response.status >= 500:
        raise SourceError(
            f"gelbeseiten.de antwortet auf die Folgeseite mit HTTP {response.status}.",
            "Später erneut versuchen.",
        )
    if response.status != 200:
        raise _not_found("Die Folgeseite wurde nicht gefunden.")
    if not response.is_json:
        raise _not_found("Die Folgeseite wurde nicht gefunden (kein JSON).")
    try:
        payload = response.json()
    except ValueError as exc:
        raise SourceError(
            "Die Folgeseite war kein gültiges JSON.",
            "Später erneut versuchen; bei Wiederholung gelbeseiten branchen STICHWORT.",
        ) from exc
    return parse_ajax(payload)


def _matches_filter(hit: dict, offen: bool, min_stars: float | None, stadtteil: str | None) -> bool:
    if offen and hit.get("geoeffnet") is not True:
        return False
    if min_stars is not None:
        rating = hit.get("bewertung")
        if rating is None or rating < min_stars:
            return False
    if stadtteil:
        wanted = norm_variants(stadtteil)
        present = norm_variants(str(hit.get("stadtteil") or ""))
        if not (wanted & present):
            return False
    return True


def _collect(
    client: Client,
    slug: str,
    ort_slug: str,
    branch_term: str,
    *,
    limit: int,
    offen: bool = False,
    min_stars: float | None = None,
    stadtteil: str | None = None,
    sorting: str = "standard",
    known_branch: bool = True,
) -> list[dict]:
    page = _list_page(
        client, slug, ort_slug, branch_term, known_branch=known_branch
    )
    collected = list(page.hits)
    seen = {hit.get("uuid") for hit in collected if hit.get("uuid")}
    total = page.total
    base_form = dict(page.next_form) if page.next_form else None
    form = dict(base_form) if base_form else None
    try:
        base_position = int((base_form or {}).get("position", "0"))
    except ValueError:
        base_position = 0
    initial_count = len(collected)
    pages = 0

    def count_matching() -> int:
        return sum(
            1
            for hit in collected
            if _matches_filter(hit, offen, min_stars, stadtteil)
        )

    while form is not None and pages < MAX_PAGES:
        target_size = min(total, MAX_RESULTS) if total is not None else MAX_RESULTS
        if len(collected) >= target_size:
            break
        if sorting == "standard":
            if count_matching() >= limit:
                break
        elif len(collected) >= MAX_RESULTS:
            break
        pages += 1
        page2 = _fetch_ajax(client, form)
        new_hits = [hit for hit in page2.hits if hit.get("uuid") not in seen]
        if not new_hits:
            break
        collected.extend(new_hits)
        seen.update(hit.get("uuid") for hit in new_hits if hit.get("uuid"))
        if page2.total is not None:
            total = page2.total
        if page2.next_form:
            form = dict(page2.next_form)
        else:
            target_size = min(total, MAX_RESULTS) if total is not None else MAX_RESULTS
            if len(collected) < target_size:
                form = dict(base_form or {})
                form["position"] = str(base_position + (len(collected) - initial_count))
            else:
                form = None
    return collected


def _public_hit(hit: dict, number: int) -> dict:
    return {
        "nummer": number,
        "name": hit.get("name") or "",
        "adresse": hit.get("adresse") or "",
        "stadtteil": hit.get("stadtteil"),
        "telefon": hit.get("telefon") or None,
        "webseite": hit.get("webseite"),
        "bewertung": hit.get("bewertung"),
        "bewertungen": hit.get("bewertungen"),
        "geoeffnet": hit.get("geoeffnet"),
        "schliesst": hit.get("schliesst"),
        "uuid": hit.get("uuid") or "",
    }


def _sort_hits(hits: list[dict], sorting: str) -> list[dict]:
    if sorting == "name":
        return sorted(hits, key=lambda hit: norm(hit.get("name") or ""))
    if sorting == "bewertung":
        return sorted(
            hits,
            key=lambda hit: (
                hit.get("bewertung") is None,
                -(hit.get("bewertung") or 0.0),
                norm(hit.get("name") or ""),
            ),
        )
    return hits


def _filter_labels(offen: bool, min_stars: float | None, stadtteil: str | None) -> list[str]:
    labels = []
    if offen:
        labels.append("geöffnet")
    if min_stars is not None:
        labels.append(f"mind. {format_rating(min_stars)} Sterne")
    if stadtteil:
        labels.append(f"Stadtteil {stadtteil}")
    return labels


def _search_text(
    hits: list[dict],
    *,
    limit: int,
    limit_given: bool,
    filter_labels: list[str],
) -> str:
    lines: list[str] = []
    for number, hit in enumerate(hits, start=1):
        address = hit.get("adresse") or ""
        if hit.get("stadtteil"):
            address = f"{address} ({hit['stadtteil']})" if address else f"({hit['stadtteil']})"
        lines.append(f"{number}) {hit.get('name', '')} — {address}".rstrip())
        parts = []
        if hit.get("telefon"):
            parts.append(f"Telefon: {hit['telefon']}")
        if hit.get("geoeffnet") is True:
            if hit.get("schliesst"):
                parts.append(f"geöffnet bis {hit['schliesst']}")
            elif hit.get("hinweis"):
                parts.append(hit["hinweis"])
            else:
                parts.append("geöffnet")
        elif hit.get("geoeffnet") is False:
            if hit.get("hinweis"):
                parts.append(f"geschlossen, {hit['hinweis']}")
            else:
                parts.append("geschlossen")
        if hit.get("bewertung") is not None:
            count = hit.get("bewertungen")
            count_text = f" ({count} Bewertungen)" if count is not None else ""
            parts.append(f"★ {format_rating(hit['bewertung'])}{count_text}")
        if parts:
            lines.append(" · ".join(parts))
    if limit_given:
        summary = f"{len(hits)} Treffer (Limit {limit})"
    elif filter_labels:
        summary = f"{len(hits)} Treffer (gefiltert: {', '.join(filter_labels)})"
    else:
        summary = f"{len(hits)} Treffer"
    lines.append(summary)
    return "\n".join(lines)


def cmd_suche(args) -> int:  # noqa: ANN001
    limit = _parse_limit(args.limit)
    min_stars = _parse_min_stars(args.min_sterne)
    sorting = _parse_sort(args.sortierung)
    stadtteil = (args.stadtteil or "").strip() or None
    client = Client()
    slugs = load_branches(client)
    slug = branch_or_fail(args.branche, slugs)
    ort = (args.ort or get_ort() or "").strip()
    if not ort:
        raise UsageError(
            "Kein Ort angegeben und kein Standardort gespeichert.",
            "gelbeseiten config ort ORT",
        )
    collected = _collect(
        client,
        slug,
        _ort_slug(ort),
        args.branche,
        limit=limit,
        offen=bool(args.offen),
        min_stars=min_stars,
        stadtteil=stadtteil,
        sorting=sorting,
        known_branch=slug in slugs,
    )
    filtered = [
        hit
        for hit in collected
        if _matches_filter(hit, bool(args.offen), min_stars, stadtteil)
    ]
    sorted_hits = _sort_hits(filtered, sorting)
    limited = sorted_hits[:limit]
    public = [_public_hit(hit, number) for number, hit in enumerate(limited, start=1)]
    labels = _filter_labels(bool(args.offen), min_stars, stadtteil)
    payload = {
        "branche": args.branche,
        "ort": ort,
        "anzahl": len(public),
        "gefiltert": labels,
        "treffer": public,
    }
    save_last_search(
        {
            "branche": args.branche,
            "ort": ort,
            "slug": slug,
            "ort_slug": _ort_slug(ort),
            "treffer": limited,
        }
    )
    text = _search_text(
        limited,
        limit=limit,
        limit_given=args.limit is not None,
        filter_labels=labels,
    )
    emit(args, payload, text)
    return 0


def _fetch_detail(client: Client, uuid: str) -> DetailPage:
    response = client.get(f"/gsbiz/{quote(uuid, safe='')}")
    current = response
    for _ in range(6):
        if current.status not in {301, 302, 303, 307, 308}:
            break
        if not current.location:
            raise _not_found("Dieser Eintrag wurde nicht gefunden.")
        target = client.resolve(current.location, current.url)
        target_path = urlsplit(target).path
        if "suche" in target_path.lower() or not target_path.startswith("/gsbiz/"):
            raise _not_found("Dieser Eintrag wurde nicht gefunden.")
        current = client.get(url_to_path(target, client.base_url))
    if current.status in {404, 410}:
        raise _not_found("Dieser Eintrag wurde nicht gefunden.")
    if current.status == 429 or current.status >= 500:
        raise SourceError(
            f"gelbeseiten.de antwortet mit HTTP {current.status}.",
            "Später erneut versuchen.",
        )
    if current.status != 200 or not current.is_html:
        raise _not_found("Dieser Eintrag wurde nicht gefunden.")
    detail = parse_detail(current.text)
    if not detail.name:
        raise _not_found("Dieser Eintrag wurde nicht gefunden.")
    return detail


def _select_hit(args, value: str) -> tuple[dict, dict]:  # noqa: ANN001
    last = load_last_search()
    hits = last.get("treffer") or []
    if not hits:
        raise UsageError(
            "Es gibt noch keine letzte Suche.",
            "gelbeseiten suche BRANCHE ORT",
        )
    text = str(value or "").strip()
    if text.isdigit():
        number = int(text)
        if not 1 <= number <= len(hits):
            raise UsageError(
                f"Nummer {number} liegt außerhalb der letzten Suche (1–{len(hits)}).",
                "gelbeseiten suche BRANCHE ORT",
            )
        return hits[number - 1], last
    wanted = norm_variants(text)
    matches = [
        hit for hit in hits if wanted & norm_variants(str(hit.get("name") or ""))
    ]
    if not matches:
        matches = [
            hit
            for hit in hits
            if norm(text) and norm(text) in norm(str(hit.get("name") or ""))
        ]
    if not matches:
        raise NotFoundError(
            f"Kein Treffer {value!r} in der letzten Suche.",
            "gelbeseiten suche BRANCHE ORT",
        )
    if len(matches) == 1:
        return matches[0], last
    if getattr(args, "erster", False):
        return matches[0], last
    if getattr(args, "json", False) or not sys.stdin.isatty() or not sys.stdout.isatty():
        names = "; ".join(f"{index}) {hit['name']}" for index, hit in enumerate(matches, 1))
        raise UsageError(
            f"Mehrere Treffer passen zu {value!r}: {names}.",
            "gelbeseiten zeige NAME --erster",
        )
    for index, hit in enumerate(matches, start=1):
        print(f"{index}) {hit['name']}", file=sys.stderr)
    try:
        choice = input(f"Auswahl [1-{len(matches)}]: ").strip()
    except (EOFError, KeyboardInterrupt) as exc:
        raise UsageError(
            "Keine Auswahl getroffen.",
            "gelbeseiten zeige NAME --erster",
        ) from exc
    if not choice.isdigit() or not 1 <= int(choice) <= len(matches):
        raise UsageError(
            "Ungültige Auswahl.",
            "gelbeseiten zeige NAME --erster",
        )
    return matches[int(choice) - 1], last


def _detail_address(detail: DetailPage, hit: dict) -> str:
    address = detail.adresse or hit.get("adresse") or ""
    district = hit.get("stadtteil")
    if district and "(" not in address:
        address = f"{address} ({district})"
    return address


def cmd_zeige(args) -> int:  # noqa: ANN001
    hit, _last = _select_hit(args, args.ziel)
    client = Client()
    detail = _fetch_detail(client, hit.get("uuid") or "")
    address = _detail_address(detail, hit)
    payload = {
        "name": detail.name,
        "adresse": address,
        "telefon": detail.telefon or None,
        "webseite": detail.webseite or None,
        "bewertung": detail.bewertung,
        "bewertungen": detail.bewertungen,
        "oeffnungszeiten": detail.oeffnungszeiten,
        "branchen": detail.branchen,
        "uuid": detail.uuid or hit.get("uuid") or "",
    }
    lines = [f"Name: {detail.name}", f"Adresse: {address}"]
    if detail.telefon:
        lines.append(f"Telefon: {detail.telefon}")
    if detail.webseite:
        lines.append(f"Webseite: {detail.webseite}")
    if detail.bewertung is not None:
        count = detail.bewertungen
        count_text = f" ({count} Bewertungen)" if count is not None else ""
        lines.append(f"Bewertung: ★ {format_rating(detail.bewertung)}{count_text}")
    lines.append("Öffnungszeiten:")
    for day, times in detail.oeffnungszeiten.items():
        lines.append(f"{day}: {times}")
    if detail.branchen:
        lines.append("Branchen: " + ", ".join(detail.branchen))
    emit(args, payload, "\n".join(lines))
    return 0


def _vcard_text(name: str, phone: str) -> str:
    def escape(value: str) -> str:
        return (
            value.replace("\\", "\\\\")
            .replace(";", "\\;")
            .replace(",", "\\,")
            .replace("\n", "\\n")
        )

    lines = ["BEGIN:VCARD", "VERSION:3.0", f"FN:{escape(name)}"]
    if phone:
        lines.append(f"TEL;TYPE=work,voice:{phone}")
    lines.append("END:VCARD")
    return "\n".join(lines) + "\n"


def cmd_vcard(args) -> int:  # noqa: ANN001
    hit, _last = _select_hit(args, args.ziel)
    client = Client()
    detail = _fetch_detail(client, hit.get("uuid") or "")
    vcard = _vcard_text(detail.name, detail.telefon)
    payload = {"name": detail.name, "vcard": vcard}
    emit(args, payload, vcard, force_text=True)
    return 0


def cmd_watch(args) -> int:  # noqa: ANN001
    client = Client()
    slugs = load_branches(client)
    slug = branch_or_fail(args.branche, slugs)
    ort = (args.ort or get_ort() or "").strip()
    if not ort:
        raise UsageError(
            "Kein Ort angegeben und kein Standardort gespeichert.",
            "gelbeseiten config ort ORT",
        )
    ort_slug = _ort_slug(ort)
    hits = _collect(
        client,
        slug,
        ort_slug,
        args.branche,
        limit=WATCH_LIMIT,
        sorting="standard",
        known_branch=slug in slugs,
    )
    key = f"{slug}|{ort_slug}"
    previous = load_watch(key)
    current_ids = [hit.get("uuid") for hit in hits if hit.get("uuid")]
    if "uuids" not in previous:
        save_watch(
            key,
            {
                "branche": args.branche,
                "ort": ort,
                "uuids": current_ids,
            },
        )
        public = [_public_hit(hit, number) for number, hit in enumerate(hits, start=1)]
        payload = {"ausgangsstand": True, "anzahl": len(hits), "neu": []}
        text = f"Ausgangsstand gespeichert: {len(hits)} {plural_entries(len(hits))}"
        emit(args, payload, text)
        return 0
    old_ids = set(previous.get("uuids") or [])
    new_hits = [hit for hit in hits if hit.get("uuid") not in old_ids]
    save_watch(
        key,
        {
            "branche": args.branche,
            "ort": ort,
            "uuids": current_ids,
        },
    )
    public = [_public_hit(hit, number) for number, hit in enumerate(new_hits, start=1)]
    payload = {"ausgangsstand": False, "anzahl": len(new_hits), "neu": public}
    if not new_hits:
        text = "Keine neuen Einträge seit dem letzten Aufruf."
    else:
        lines = [
            f"{hit.get('name', '')} — {hit.get('adresse', '')}".rstrip()
            for hit in new_hits
        ]
        lines.append(f"{len(new_hits)} neue {plural_entries(len(new_hits))}")
        text = "\n".join(lines)
    emit(args, payload, text)
    return 0


def cmd_branchen(args) -> int:  # noqa: ANN001
    client = Client()
    slugs = load_branches(client)
    keyword = (args.stichwort or "").strip()
    selected = matching_branches(keyword, slugs) if keyword else sorted(
        slugs, key=display_name
    )
    branches = [{"name": display_name(slug), "slug": slug} for slug in selected]
    payload = {"anzahl": len(branches), "branchen": branches}
    if branches:
        text = "\n".join(f"{item['name']} ({item['slug']})" for item in branches)
    elif keyword:
        text = f"Keine Branche zu {keyword!r} gefunden."
    else:
        text = "Keine Branchen gefunden."
    emit(args, payload, text)
    return 0


def cmd_config(args) -> int:  # noqa: ANN001
    action = (args.aktion or "").strip().lower()
    if not action:
        ort = get_ort()
        path = config_path()
        payload = {"ort": ort, "pfad": str(path)}
        if ort:
            text = f"Ort: {ort}\nPfad: {path}"
        else:
            text = f"Ort: (nicht gesetzt)\nPfad: {path}"
        emit(args, payload, text)
        return 0
    if action != "ort":
        raise UsageError(
            f"Unbekannte Aktion für config: {args.aktion!r}.",
            "gelbeseiten config ort ORT",
        )
    value = (args.wert or "").strip()
    if not value:
        raise UsageError(
            "Für config ort fehlt der Ort.",
            "gelbeseiten config ort ORT",
        )
    path = set_ort(value)
    payload = {"ort": value, "pfad": str(path)}
    text = f"Standardort gespeichert: {value}\nPfad: {path}"
    emit(args, payload, text)
    return 0
