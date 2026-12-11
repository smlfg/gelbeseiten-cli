# Pflicht-QA: gelbeseiten-cli

- Datum: 2026-12-10
- Version: 0.1.0
- Commit: 0631892 (`docs(ux): UX-Gate-Bericht`); Nachprüfung 2026-12-11 mit Fixes 78bd6a2, 84f1344, 328b387
- Prüfer: unabhängige QA-Iteration (find -> file, keine Code-Fixes); Fix-Nachprüfung S6
- Frische Installation: `pipx install git+https://github.com/smlfg/gelbeseiten-cli` in `scratch/pipx`, aufgerufen über `PATH=$PWD/scratch/pipx/bin`
- Live nur lesende GETs auf öffentliche Seiten; Fake-Läufe gegen `tests/harness/fake_server.py` mit den `ux-routes`.

## Prüfungen

| Prüfung | Befehl | Erwartet | Ergebnis | Beleg (gekürzt) |
|---|---|---|---|---|
| P01 Frische Installation | `pipx install git+https://github.com/smlfg/gelbeseiten-cli`; `gelbeseiten --version` | Installationslog ohne Fehler, Befehl im PATH, Version 0.1.0 | OK | `installed package gelbeseiten-cli 0.1.0`; `gelbeseiten 0.1.0` |
| P02 README-Schnellstart Suche | `gelbeseiten suche Zahnarzt Heilbronn --offen` (PTY, Fake) | Exit 0, lesbare Treffer mit Name, Adresse, Telefon, Bewertung | OK | `1) Zahnarztpraxis am Marktplatz — …` / `Telefon: 07131 1234501 · geöffnet bis 18:00 · ★ 4,8` / `4 Treffer (gefiltert: geöffnet)` |
| P03 README-Schnellstart Detail | `gelbeseiten zeige 1` (PTY, Fake) | Exit 0, Detail inkl. Öffnungszeiten je Wochentag | OK | 7 Wochentage, `Branchen: Zahnärzte` |
| P04 README-Schnellstart Filter | `gelbeseiten suche Schlüsseldienst Stuttgart --min-sterne 4 --limit 5` (PTY, Fake) | Exit 0, genau 5 Treffer, alle ≥ 4 Sterne | OK | 5 Treffer, Bewertungen 4,2–4,9, `5 Treffer (Limit 5)` |
| P05 README-Schnellstart vCard | `gelbeseiten vcard 1 > scratch/eintrag.vcf` | Exit 0, valide vCard 3.0 | OK | `BEGIN:VCARD` / `VERSION:3.0` / `FN:Schlüsseldienst Blitz` / `END:VCARD` |
| P06 README-Schnellstart Watch | `gelbeseiten watch Zahnarzt Heilbronn` zweimal | 1. Aufruf Ausgangsstand, 2. Aufruf keine neuen | OK | `Ausgangsstand gespeichert: 6 Einträge`; `Keine neuen Einträge seit dem letzten Aufruf.` |
| P07 Branchenliste | `gelbeseiten branchen zahn` (Fake) | Exit 0, Branche Zahnarzt enthalten | OK | `Zahnarzt (zahnarzt)` |
| P08 Config | `gelbeseiten config ort Heilbronn`; `gelbeseiten config` | Ort wird gespeichert und angezeigt, Datei 0600 | OK | `Standardort gespeichert: Heilbronn`; `Ort: Heilbronn`; `-rw------- config.json` |
| P09 Hilfe/Version | `gelbeseiten --help`, `--version`, `<sub> --help` | jeweils Exit 0 | OK | `usage: gelbeseiten …`; Exit 0 für alle Unterkommandos |
| P10 Text vs. JSON | Suche im PTY und per Pipe | TTY lesbarer Text, Pipe genau ein JSON-Objekt | OK | PTY `1) … — …`; Pipe `{"branche": …}` |
| P11 `--json` in beiden Stellungen | `gelbeseiten --json <cmd> …` und `gelbeseiten <cmd> … --json` für alle Unterkommandos | genau ein parsebares JSON-Objekt | OK | `suche`, `zeige`, `vcard`, `watch`, `branchen`, `config` jeweils valide |
| P12 Netzfehler | `GELBESEITEN_BASE_URL=http://127.0.0.1:1 gelbeseiten suche …` | Exit 3, nächster Schritt, kein Traceback | OK | `Netzwerkfehler … ConnectionError.`; Exit 3 |
| P13 Strg+C | Suche im PTY, danach `^C` | Abbruchmeldung, kein Traceback | OK | `Fehler: Abgebrochen (Strg+C).`; `Nächster Schritt: …`; kein Traceback |
| P14 Unbekannte Branche | `gelbeseiten suche Doesnotexist Heilbronn` (live) | Exit 2 mit Branchenvorschlägen | OK | `Unbekannte Branche: 'Doesnotexist'. Ähnliche Branchen: Dentist.` |
| P15 Unbekannter Ort | `gelbeseiten suche Zahnarzt Nirgendwofoo` (live) | Exit 1 „nicht gefunden“ mit nächstem Schritt | OK (nach Fix 78bd6a2) | Exit 1: `{"fehler": "Der Ort wurde nicht gefunden.", "naechster_schritt": "Ort prüfen oder gelbeseiten config ort ORT"}` |
| P16 Unbekannte UUID | letzte Suche mit unbekannter UUID, `gelbeseiten zeige 1` (live) | Exit 1, nächster Schritt, kein Traceback | OK | `Dieser Eintrag wurde nicht gefunden.`; Exit 1 |
| P17 Live-Suche plausibel | `gelbeseiten suche Zahnarzt Heilbronn --limit 5` (live) | echte Treffer mit Ort, Telefon, Bewertung | OK | `Tripps Wolf Dr.med.dent. | Heilbronner Str. 40, 74211 Leingarten | 07131 8 98 50 08 | 5.0` |
| P18 Filter `--offen` | `gelbeseiten suche Schlüsseldienst Stuttgart --offen --limit 15` (live) | jeder Treffer geöffnet | OK | 15 Treffer, 15 geöffnet, 0 Verletzungen |
| P19 Filter `--min-sterne` | `gelbeseiten suche Zahnarzt Heilbronn --min-sterne 4 --limit 15` (live) | jeder Treffer ≥ 4, ohne Bewertung fällt raus | OK | 15 Treffer, 0 Verletzungen |
| P20 Filter `--stadtteil` | `gelbeseiten suche Schlüsseldienst Stuttgart --stadtteil West --limit 10` (live) | jeder Treffer Stadtteil West | OK | 10 Treffer, 10× `West`, 0 Verletzungen |
| P21 Sortierung Bewertung | `gelbeseiten suche Zahnarzt Heilbronn --sortierung bewertung --limit 12` (live) | absteigend nach Bewertung | OK | `[5.0, 5.0, …, 5.0]`, absteigend |
| P22 Sortierung Name | `gelbeseiten suche Zahnarzt Heilbronn --sortierung name --limit 12` (live) | aufsteigend nach normalisiertem Namen | OK | `Andronic …`, `Arbeitsgemeinschaft …`, `Behrens …`, `Böckler …` |
| P23 Namensauflösung live | Suche, dann `gelbeseiten zeige "zahnaerzte am schlossberg"` (live) | trifft „Zahnärzte am Schlossberg …“ trotz Umlaut-Transkription | OK | Detail `Zahnärzte am Schlossberg Dr. Antonia Walz · Dr. Naser & Kollegen` |
| P24 Mehrdeutige Auswahl | `gelbeseiten zeige Praxis` ohne TTY; mit `--erster` | ohne TTY Exit 2 mit Kandidaten, `--erster` trifft | OK | Exit 2 mit 3 Kandidaten; `--erster` liefert Detail |
| P25 Interaktive Auswahl | PTY `zeige Praxis`, Eingabe `9` bzw. leere Eingabe | Exit 2, klare Meldung, kein Traceback | OK | `Ungültige Auswahl.` / `Auswahl [1-3]:`; Exit 2 |
| P26 Detail-Öffnungszeiten | `gelbeseiten zeige 1` bei Zahnarzt (live) | Öffnungszeiten je Wochentag | OK | `{'Montag': '08:00 – 18:00', …, 'Freitag': '08:00 – 17:00'}` |
| P27 Detail 24h-Betrieb | `gelbeseiten zeige 1` bei 24h-Schlüsseldienst (live) | Öffnungszeiten sinnvoll, mind. „24h Service“ | OK (nach Fix 84f1344) | `Öffnungszeiten:` / `Täglich: 24h Service`; JSON `{"Täglich": "24h Service"}` |
| P28 Leere Treffer | `gelbeseiten suche Zahnarzt Heilbronn --offen --limit 15` (live, abends) | anzahl 0 nur bei echt leer nach Filter, Exit 0 | OK | `anzahl 0`, Exit 0, ungefiltert gab es Treffer, alle geschlossen |
| P29 Grenzwerte Filter | `--limit 0`, `--limit 201`, `--min-sterne 9`, `--min-sterne abc`, `--sortierung foo` | Exit 2 mit erlaubten Werten | OK | `Ungültiger Wert für …`; Exit 2 je Fall |
| P30 Fehlende Vorgaben | `suche Zahnarzt` ohne Ort/Config; `zeige 1` ohne letzte Suche | Exit 2 mit nächstem Schritt | OK | `Kein Ort …` / `Es gibt noch keine letzte Suche.`; Exit 2 |
| P31 Dateirechte | Config/State/Cache nach Nutzung prüfen | Datei 0600, App-Ordner 0700 | OK | `600 …/config.json`, `600 …/watch-….json`, `700 …/gelbeseiten-cli` |
| P32 Branchenfilter | `gelbeseiten branchen zahnarzt` (live) | nur passende Branchen zum Stichwort | OK (nach Fix 328b387) | `{"anzahl": 2, "branchen": [{"name": "Zahnarzt", …}, {"name": "Zahnarzt notdienst", …}]}`; „zahnärzte“ → nur `Zahnarzt` |
| P33 Testsuite (Begleitbeleg) | `scratch/venv/bin/pytest -q` | grün | OK | `73 passed in 30.72s` |

## Zählung

- OK: 33
- FAIL: 0
- gesamt: 33

## Behobene FAILs (Nachprüfung 2026-12-11)

1. **P15 Unbekannter Ort wird als unbekannte Branche gemeldet.** Behoben in
   `78bd6a2`: Ein Redirect einer aufgelösten Branche auf `/suche` gilt jetzt als
   „nicht gefunden“ (Exit 1); nur eine unbekannte Branche ohne Sitemap-Treffer
   bleibt Exit 2. Live erneut: `suche Zahnarzt Nirgendwofoo` → Exit 1,
   `Der Ort wurde nicht gefunden.`
2. **P27 Detailansicht verliert Öffnungszeiten von 24h-Betrieben.** Behoben in
   `84f1344`: Der Parser übernimmt auch Öffnungszeiten ohne Wochentagsraster.
   Live erneut: `zeige 1` → `Täglich: 24h Service`.
3. **P32 `branchen STICHWORT` liefert irrelevante Treffer.** Behoben in
   `328b387`: Fuzzy-Treffer erst ab Ratio 0,85. Live erneut:
   `branchen zahnarzt` → nur `Zahnarzt` und `Zahnarzt notdienst`; keine
   HNO-Treffer. `branchen zahnärzte` → nur `Zahnarzt`.
4. Begleitend nach den Fixes: `scratch/venv/bin/pytest -q` → `77 passed`;
   `python3 tests/harness/ux_check.py .` und `ux_session.py .` → je Exit 0.

## Beobachtungen (kein FAIL)

- Detailadresse kann den Stadtteil doppelt tragen, z. B. `Stuttgart-West (West)`,
  wenn die Quelladresse den Stadtteil bereits enthält.
- Live-Treffer für „Zahnarzt Heilbronn“ enthalten auch umliegende Orte
  (Leingarten, Möckmühl, Ludwigsburg); das entspricht der Trefferliste der
  Quelle und ist kein Werkzeugfehler.
