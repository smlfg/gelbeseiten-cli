# Schnittstelle: gelbeseiten

Befehl im PATH: `gelbeseiten`. Python ≥ 3.10, nur `argparse` und
`httpx`/`requests` (HTML-Parsing mit `beautifulsoup4`, falls nötig). Es gibt
keinen Login und keine schreibende Aktion.

## Globale Optionen

Diese Optionen gelten vor **und** nach dem Unterkommando:

| Option | Wirkung |
|---|---|
| `--json` | Ausgabe als genau ein JSON-Objekt auf stdout (auch im TTY). |
| `--version` | Version ausgeben, Exit 0. |
| `--help` | Hilfe ausgeben, Exit 0. |

Ohne `--json` gilt: stdout ist ein TTY → lesbare Textausgabe; stdout ist keine
TTY (Pipe/Datei) → JSON. Ausnahme ist `vcard`: Es schreibt die vCard immer als
Text, außer `--json` ist gesetzt (dann `{"name": …, "vcard": …}`).

## Unterkommandos

### `gelbeseiten suche BRANCHE [ORT] [Optionen]`

Sucht Betriebe einer Branche in einem Ort. `BRANCHE` und `ORT` sind
positionale Begriffe (Name, kein Slug, keine ID). Fehlt `ORT`, gilt der in der
Config gespeicherte Standardort; ist keiner gesetzt, Exit 2 mit dem Hinweis
`gelbeseiten config ort ORT`.

| Option | Bedeutung |
|---|---|
| `--offen` | Nur Treffer, die laut Quelle gerade geöffnet sind. |
| `--min-sterne N` | Nur Treffer mit Bewertung ≥ N; ohne Bewertung fällt raus. |
| `--stadtteil NAME` | Nur Treffer mit diesem Stadtteil/Ortsteil. |
| `--sortierung bewertung\|name\|standard` | Sortierung, Standard `standard`. |
| `--limit N` | Höchstens N Treffer (1–200); Standard 20. |

Filter werden vor Sortierung und Limit angewendet; reichen die Treffer einer
Seite nicht, werden Folgeseiten über `POST /ajaxsuche` nachgeladen. Die
Nummern der Ausgabe gelten für die zuletzt angezeigte Suche.

### `gelbeseiten zeige NR|NAME [--erster]`

Zeigt Details eines Eintrags aus der letzten Suche. `NR` ist die Nummer aus
der Liste, `NAME` ein Name oder Teilname aus der letzten Suche. Bei
Mehrdeutigkeit entscheidet im TTY eine nummerierte Auswahl; ohne TTY endet der
Befehl mit Exit 2 und einer Liste. `--erster` wählt für Agenten ohne
Rückfrage den ersten Treffer.

### `gelbeseiten vcard NR|NAME [--erster]`

Schreibt eine vCard 3.0 (`BEGIN:VCARD` … `END:VCARD`) nach stdout, z. B. nach
`> eintrag.vcf`. Auswahl wie bei `zeige`.

### `gelbeseiten watch BRANCHE [ORT]`

Vergleicht die aktuelle Trefferliste mit dem gespeicherten Stand. Der erste
Aufruf speichert den Ausgangsstand und meldet ihn; jeder weitere Aufruf nennt
nur seitdem neue Einträge. Zustand unter
`~/.local/state/gelbeseiten-cli` (Ordner 0700, Datei 0600).

### `gelbeseiten branchen [STICHWORT]`

Listet Branchen aus der Sitemap, optional gefiltert nach `STICHWORT`
(tippfehlertolerant, Umlaute egal). Dient auch als nächster Schritt bei einer
unbekannten Branche.

### `gelbeseiten config ort ORT`

Setzt den Standardort in `~/.config/gelbeseiten-cli/config.json` (Datei 0600,
Ordner 0700). Ohne Argument zeigt `gelbeseiten config` die aktuelle
Konfiguration.

## Ausgabeformate

Text (TTY): lesbare Zeilen wie in `docs/UX.md`, z. B.
`1) Name — Adresse (Stadtteil)`, `Telefon: … · geöffnet bis 18:00 · ★ 4,8 (24 Bewertungen)`
und eine Zusammenfassung `N Treffer (gefiltert: geöffnet)`.

JSON (`--json` oder Pipe) – je Unterkommando genau ein Objekt:

| Kommando | JSON-Schlüssel |
|---|---|
| `suche` | `branche`, `ort`, `anzahl`, `gefiltert`, `treffer[]` mit `nummer`, `name`, `adresse`, `stadtteil`, `telefon`, `webseite`, `bewertung`, `bewertungen`, `geoeffnet`, `schliesst`, `uuid` |
| `zeige` | `name`, `adresse`, `telefon`, `webseite`, `bewertung`, `bewertungen`, `oeffnungszeiten` (Wochentag → Zeit), `branchen[]`, `uuid` |
| `vcard` | `name`, `vcard` |
| `watch` | `ausgangsstand` (bool), `anzahl`, `neu[]` |
| `branchen` | `anzahl`, `branchen[]` mit `name`, `slug` |
| `config` | `ort`, `pfad` |

Bei Fehlern mit `--json` steht ebenfalls genau ein JSON-Objekt auf stdout:
`{"fehler": "…", "naechster_schritt": "…"}`. Prompts und Diagnosen gehen auf
stderr.

## Exit-Codes

| Code | Bedeutung |
|---|---|
| `0` | Erfolg, auch bei echter leerer Trefferliste (`"anzahl": 0`). |
| `1` | Nicht gefunden: unbekannter Ort, unbekannte UUID, 302/30x auf `/suche`, 200 mit falschem Inhalt (z. B. text/html statt JSON). |
| `2` | Aufruf-/Usage-Fehler: fehlende/falsche Argumente, ungültiger Filterwert, mehrdeutige Auswahl ohne TTY, unbekannte Branche (mit Vorschlägen). |
| `3` | Netz-/Quellfehler: Timeout, Verbindungsfehler, HTTP 5xx, kaputte Antwort, Hinweis „zu viele Treffer“/„Suche einschränken“ statt Ergebnissen. |
| `4` | Login nötig (reserviert; dieser Dienst ist rein lesend, wird nicht verwendet). |

Fehler nennen immer den nächsten Schritt (z. B.
`gelbeseiten branchen STICHWORT`), auch bei Strg+C/EOF ohne Traceback.
Ungültige Filterwerte (z. B. `--min-sterne 9`) sind Exit 2 mit erlaubtem
Wertebereich, nie `"anzahl": 0`.

## Umgebungsvariablen

| Variable | Wirkung |
|---|---|
| `GELBESEITEN_BASE_URL` | Basis-URL (Standard `https://www.gelbeseiten.de`); für Fake-Server. |
| `GELBESEITEN_HEUTE` | Festes Datum `JJJJ-MM-TT` für Öffnungszeiten/„jetzt geöffnet“ (nur Tests). |
| `XDG_CONFIG_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME` | Standardpfade überschreiben (Tests). |

## Config, State, Cache

| Zweck | Pfad | Rechte |
|---|---|---|
| Config (Standardort) | `~/.config/gelbeseiten-cli/config.json` | Datei 0600, Ordner 0700 |
| Watch-Zustand | `~/.local/state/gelbeseiten-cli/*.json` | Datei 0600, Ordner 0700 |
| Cache (10 Minuten) | `~/.cache/gelbeseiten-cli/` | Ordner 0700 |

Alle Pfade respektieren `XDG_*`; in Tests zeigen sie in ein frisches
Verzeichnis unter `scratch/tmp`. Es gibt keine Zugangsdaten.

## Beispielaufrufe

```text
gelbeseiten suche Zahnarzt Heilbronn --offen
gelbeseiten zeige 1
gelbeseiten suche Schlüsseldienst Stuttgart --min-sterne 4 --limit 5
gelbeseiten vcard 1 > eintrag.vcf
gelbeseiten watch Zahnarzt Heilbronn
gelbeseiten branchen zahn
gelbeseiten config ort Heilbronn
```
