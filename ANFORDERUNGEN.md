# Anforderungen: gelbeseiten-cli

## Zweck

`gelbeseiten` bringt das Branchenbuch Gelbe Seiten (gelbeseiten.de) ins
Terminal. Menschen und Agenten finden Betriebe einer Branche in einem Ort,
sehen Öffnungszeiten, Telefonnummer, Webseite und Bewertung, exportieren einen
Eintrag als vCard und beobachten eine gespeicherte Suche auf neue Einträge.
Das Werkzeug ist rein lesend: kein Login, keine schreibende Web-Aktion, keine
Massenexporte.

## Nutzer-Aufgaben

Beantwortet werden Fragen wie:

- „Welcher Zahnarzt in Heilbronn hat jetzt offen und mindestens 4 Sterne,
  mit Telefonnummer?“
- „Zeig mir die Schlüsseldienste in Stuttgart mit mindestens 4 Sternen,
  höchstens fünf Treffer.“
- „Welche Öffnungszeiten und Webseite hat der erste Treffer?“
- „Gib mir den Eintrag als vCard für das Adressbuch.“
- „Sag mir, welche neuen Zahnärzte in Heilbronn seit dem letzten Aufruf
  dazugekommen sind.“

Die wichtigsten Abläufe stehen als abtippbare Sitzungen in `docs/UX.md` und
werden in `tests/acceptance/` als Akzeptanztests geprüft.

## Nachfrage

Stand 10.12.2026 (Demand-Gate, Quellen siehe Tool-Brief):

- GitHub-Suchen `gelbe seiten mcp`, `das oertliche mcp`, `branchenbuch mcp`:
  0 Treffer.
- PyPI `gelbeseiten` und `gelbe-seiten`: 404.
- npm: nur `n8n-nodes-gelbeseiten-directory` (06/2026, n8n-Scraper, kein CLI).
- Wiederkehrende Eigenbau-Scraper belegen den Bedarf:
  `EpicSaber/gelbeseiten-de-scraper` (06/2026),
  `EpicSaber/gelbe-seiten-scraper` (06/2026),
  `praveencs87/gelbe-seiten-scraper` (07/2026),
  `Rel8ble/gelbe-seiten-scraper-python` (11/2026),
  `Programmerier/Gelbe_Seiten_Scraper` (12/2025),
  `HananAlHujaily` (10/2025),
  `C0RE1312/gelbeseiten-scraper` (★3, 03/2025),
  `evilgenius786` (★1, 08/2025),
  `Patrick-Vogt/yellowscrape` (★4).

Lücke: Es gibt kein installierbares Such-/Detail-Werkzeug für das Terminal
und keinen MCP-Server. Genau diese Lücke füllt `gelbeseiten-cli`.

## Datenquelle

- HTTP(S) gegen `https://www.gelbeseiten.de` (überschreibbar über
  `GELBESEITEN_BASE_URL`).
- Erlaubte, rein lesende Routen laut `robots.txt`:
  - `GET /branchen/<branche>/<ort>` – Trefferliste.
  - `POST /ajaxsuche` – Folgeseiten der Trefferliste (Formular der Quelle).
  - `GET /gsbiz/<UUID>` – Detailseite.
  - `GET /branchenbuch/sitemap.xml` und die verlinkten
    Branchen-Sitemaps – Branchenliste.
- Nicht genutzt: `/suche`, `/Suche`, `/prg`, `/regionaleAnzeigen/`,
  `/mobileadserver` (robots-disallowed). Freitextsuche ist damit bewusst
  ausgeschlossen.
- Höflichkeit: eigener User-Agent mit Repo-URL, höchstens ein Request pro
  Sekunde, Cache unter `~/.cache/gelbeseiten-cli` (0700, 10 Minuten),
  `--limit` bei 200 gedeckelt.

## Grenzen

- Inoffiziell: Es gibt keine öffentliche API und keine Zusage des Betreibers.
  Das Werkzeug liest HTML/JSON so, wie es die Website ausliefert; Änderungen
  am Seitenaufbau können das Werkzeug brechen.
- Nur lesend live getestet am 10.12.2026 (GET auf Listen/Detail/Sitemap sowie
  der lesende POST der Folgeseite). Keine schreibenden Aktionen, kein Login,
  keine echten Konten.
- Eine leere Trefferliste ist nur dann Erfolg, wenn die Quelle ausdrücklich
  „keine Treffer“ meldet. Hinweise wie „zu viele Treffer“ oder
  „Suche einschränken“ sind Fehler mit nächstem Schritt, keine 0 Treffer.
- Filtern (`--offen`, `--min-sterne`, `--stadtteil`) und Sortieren nach Name
  passieren clientseitig und immer vor `--limit`; bei Bedarf werden
  Folgeseiten über `/ajaxsuche` nachgeladen.
- Keine echten Personendaten in Repo, Fixtures oder Logs. Fixtures sind
  anonymisiert (Namen/Domains auf `example.invalid`).
