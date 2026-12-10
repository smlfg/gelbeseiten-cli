# gelbeseiten-cli

Branchenbuch Gelbe Seiten im Terminal: Betriebe einer Branche in einem Ort
finden, nach „jetzt geöffnet“, Mindestbewertung und Stadtteil filtern,
sortieren, Details ansehen, als vCard exportieren und neue Einträge einer
gespeicherten Suche beobachten. Rein lesend, ohne Login.

## Schnellstart

```bash
pipx install git+https://github.com/smlfg/gelbeseiten-cli
gelbeseiten suche Zahnarzt Heilbronn --offen
gelbeseiten zeige 1
gelbeseiten suche Schlüsseldienst Stuttgart --min-sterne 4 --limit 5
gelbeseiten vcard 1 > scratch/eintrag.vcf
gelbeseiten watch Zahnarzt Heilbronn
```

`gelbeseiten suche` nimmt Branche und Ort als positionale Begriffe, nicht als
Slug oder ID. Fehlt der Ort, gilt der gespeicherte Standardort. `zeige` und
`vcard` nehmen die Nummer aus der zuletzt angezeigten Suche oder einen Namen
aus dieser Suche. Im Terminal ist die Ausgabe lesbar; mit `--json` oder bei
einer Pipe kommt genau ein JSON-Objekt. `vcard` schreibt die vCard als Text,
damit die Umleitung in eine `.vcf`-Datei funktioniert.

## Befehle

```bash
gelbeseiten suche Zahnarzt Heilbronn --offen --limit 10
gelbeseiten suche Schlüsseldienst Stuttgart --min-sterne 4 --limit 5
gelbeseiten suche Zahnarzt Heilbronn --stadtteil Mitte --sortierung bewertung
gelbeseiten zeige 1
gelbeseiten zeige "Zahnarztpraxis am Marktplatz"
gelbeseiten vcard 1 > eintrag.vcf
gelbeseiten watch Zahnarzt Heilbronn
gelbeseiten branchen zahn
gelbeseiten branchen
gelbeseiten config ort Heilbronn
gelbeseiten config
```

- `suche BRANCHE [ORT] [--offen] [--min-sterne N] [--stadtteil NAME]
  [--sortierung bewertung|name|standard] [--limit N]`
- `zeige NR|NAME [--erster]`
- `vcard NR|NAME [--erster]`
- `watch BRANCHE [ORT]`
- `branchen [STICHWORT]`
- `config [ort ORT]`

Filter werden vor der Sortierung und vor `--limit` angewendet; reichen die
Treffer einer Seite nicht, lädt das Werkzeug Folgeseiten über `/ajaxsuche`
nach. `--limit` ist bei 200 gedeckelt. Abgefragt werden nur die von
`robots.txt` erlaubten Pfade `/branchen/<branche>/<ort>`, `/ajaxsuche`,
`/gsbiz/<UUID>` sowie die Branchen-Sitemap; die Freitextsuche unter `/suche`
wird nicht benutzt. Höchstens ein Request pro Sekunde.

## Konfiguration

Die Basis-URL lässt sich für Tests oder einen Fake-Server über
`GELBESEITEN_BASE_URL` überschreiben. `GELBESEITEN_HEUTE=JJJJ-MM-TT` setzt in
Tests ein festes Datum. Der Standardort liegt in
`~/.config/gelbeseiten-cli/config.json` (0600) und wird über
`gelbeseiten config ort Heilbronn` gesetzt. Der Watch-Zustand liegt unter
`~/.local/state/gelbeseiten-cli` (Ordner 0700, Datei 0600), der Cache unter
`~/.cache/gelbeseiten-cli` (0700).

## Ausgabe und Exit-Codes

Im TTY ist die Ausgabe für Menschen lesbar (`1) Name — Adresse`,
`Telefon: … · geöffnet bis 18:00 · ★ 4,8 (24 Bewertungen)`), sonst JSON. Mit
`--json` kommt in jeder Stellung (vor oder nach dem Unterkommando) genau ein
JSON-Objekt.

| Code | Bedeutung |
|---|---|
| `0` | Erfolg, auch bei echter leerer Trefferliste (`"anzahl": 0`). |
| `1` | Nicht gefunden (unbekannter Ort/UUID, 302 auf `/suche`, falscher Inhalt). |
| `2` | Usage-Fehler, ungültiger Filterwert, mehrdeutige Auswahl ohne TTY, unbekannte Branche mit Vorschlägen. |
| `3` | Netz-/Quellfehler, kaputte Antwort, „zu viele Treffer“/„Suche einschränken“. |
| `4` | Login nötig (reserviert, hier nicht verwendet). |

## Hinweis

Inoffiziell: Das Werkzeug nutzt keine offizielle API, sondern liest die
öffentlichen Seiten von gelbeseiten.de rein lesend. Änderungen am
Seitenaufbau können es brechen. Es gibt keine schreibenden Aktionen und
keinen Login.

## Tests

```bash
python3 tests/harness/ux_check.py . --spec-only
pytest -q tests/acceptance
```

Die UX-Spezifikation steht in [docs/UX.md](docs/UX.md), die Schnittstelle in
[INTERFACE.md](INTERFACE.md), die Anforderungen in
[ANFORDERUNGEN.md](ANFORDERUNGEN.md) und die Fixtures unter
`tests/fixtures/ux/`. `tests/harness/` wird unverändert übernommen.

## Lizenz

MIT, Copyright smlfg.
