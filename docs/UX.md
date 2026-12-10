# UX-Spec: gelbeseiten

`gelbeseiten` bringt das Branchenbuch Gelbe Seiten ins Terminal: Betriebe einer
Branche in einem Ort finden, nach „jetzt geöffnet“, Mindestbewertung und
Stadtteil filtern, sortieren, Details ansehen, eine vCard erzeugen und neue
Einträge einer gespeicherten Suche beobachten. Das Werkzeug ist rein lesend;
es gibt keinen Login und keine schreibende Web-Aktion.

## Meta

Der Befehlsname im PATH ist `gelbeseiten`. Die Basis-URL lässt sich für den
Fake-Server über `GELBESEITEN_BASE_URL` überschreiben. `GELBESEITEN_HEUTE`
setzt in Tests ein festes Datum für die Anzeige von Öffnungszeiten; im
Normalbetrieb gilt das aktuelle Datum. Es gibt keine Zugangsdaten.

```ux-meta
{"tool": "gelbeseiten",
 "install": "pipx install git+https://github.com/smlfg/gelbeseiten-cli",
 "base_url_env": "GELBESEITEN_BASE_URL",
 "env": {"GELBESEITEN_HEUTE": "2026-12-10"}}
```

## Sitzungen

Die Ausgabe ist im Terminal für Menschen lesbar. `--json` gibt es zusätzlich
für Agenten; ohne TTY wird ebenfalls JSON ausgegeben. Zahlen in der Liste
verweisen auf die zuletzt angezeigte Suche. Die Beispieldaten sind frei
erfunden und anonymisiert.

### Installation und Zahnarztsuche

Die Installation landet per `pipx` im PATH. Danach sucht der Mensch mit
Branche und Ort als positionale Begriffe; `--offen` behält nur Betriebe, die
laut Quelle gerade geöffnet sind.

```ux-session
$ pipx install git+https://github.com/smlfg/gelbeseiten-cli
< gelbeseiten
$ gelbeseiten suche Zahnarzt Heilbronn --offen
< 1) Zahnarztpraxis am Marktplatz — Marktplatz 1, 74072 Heilbronn (Mitte)
< Telefon: 07131 1234501 · geöffnet bis 18:00 · ★ 4,8 (24 Bewertungen)
< 2) Zahnärzte Neckarbogen — Neckarstr. 12, 74076 Heilbronn (Ost)
< Telefon: 07131 1234502 · geöffnet bis 12:00 · ★ 4,5 (9 Bewertungen)
< 4 Treffer (gefiltert: geöffnet)
! exit 0
```

### Treffer ansehen

`zeige 1` öffnet den ersten Eintrag der letzten Suche. Die Detailansicht
nennt Adresse, Telefon, Webseite, Bewertung, Öffnungszeiten je Wochentag und
Branchen.

```ux-session
$ gelbeseiten zeige 1
< Name: Zahnarztpraxis am Marktplatz
< Adresse: Marktplatz 1, 74072 Heilbronn (Mitte)
< Telefon: 07131 1234501
< Webseite: https://praxis-marktplatz.example.invalid
< Bewertung: ★ 4,8 (24 Bewertungen)
< Öffnungszeiten:
< Montag: 08:00–18:00
< Dienstag: 08:00–18:00
< Mittwoch: 08:00–12:00
< Donnerstag: 08:00–19:00
< Freitag: 08:00–17:00
< Samstag: 09:00–12:00
< Sonntag: Geschlossen
< Branchen: Zahnärzte
! exit 0
```

### Gefilterte Schlüsseldienst-Suche

`--min-sterne` behält nur Treffer mit mindestens dieser Bewertung,
`--limit 5` kürzt erst danach auf fünf Einträge. Betriebe ohne Bewertung
fallen bei `--min-sterne` heraus.

```ux-session
$ gelbeseiten suche Schlüsseldienst Stuttgart --min-sterne 4 --limit 5
< 1) Schlüsseldienst Blitz — Hauptstr. 5, 70173 Stuttgart (Mitte)
< Telefon: 0711 1234501 · geöffnet bis 23:00 · ★ 4,9 (87 Bewertungen)
< 2) Aufsperrdienst Leuchtturm — Leuchtturmweg 2, 70178 Stuttgart (Süd)
< Telefon: 0711 1234502 · 24 Stunden Service · ★ 4,7 (33 Bewertungen)
< 5 Treffer (Limit 5)
! exit 0
```

### Eintrag als vCard exportieren

`vcard` schreibt eine Standard-vCard nach stdout, hier in eine Datei
umgeleitet. Die Nummer stammt aus der letzten Suche.

```ux-session
$ gelbeseiten vcard 1 > scratch/eintrag.vcf
$ cat scratch/eintrag.vcf
< BEGIN:VCARD
< VERSION:3.0
< FN:Schlüsseldienst Blitz
< TEL;TYPE=work,voice:0711 1234501
< END:VCARD
! exit 0
```

### Neue Einträge beobachten

`watch` speichert beim ersten Aufruf den Ausgangsstand unter
`~/.local/state/gelbeseiten-cli` (Datei 0600, Ordner 0700). Jeder weitere
Aufruf nennt nur Einträge, die seitdem neu dazugekommen sind.

```ux-session
$ gelbeseiten watch Zahnarzt Heilbronn
< Ausgangsstand gespeichert: 6 Einträge
$ gelbeseiten watch Zahnarzt Heilbronn
< Keine neuen Einträge seit dem letzten Aufruf.
! exit 0
```

## Lesende Routen

Alle Requests der Sitzungen gegen den Fake-Server. Die Antworten sind aus
echten Live-Antworten gekürzt und anonymisiert. Die Folgeseite ist die echte
`ajaxsuche`-Antwort einer zweiten Trefferliste (POST mit `position` und
`anzahl`), ebenfalls anonymisiert. Es gibt keine schreibenden Requests.

```ux-routes
[{"method":"GET","path":"/branchen/zahnarzt/heilbronn","response":"tests/fixtures/ux/branchen_zahnarzt_heilbronn.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"GET","path":"/branchen/schl%C3%BCsseldienst/stuttgart","response":"tests/fixtures/ux/branchen_schluesseldienst_stuttgart.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"GET","path":"/gsbiz/11111111-1111-4111-8111-111111111111","response":"tests/fixtures/ux/gsbiz_zahnarzt_marktplatz.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"GET","path":"/gsbiz/22222222-2222-4222-8222-222222222222","response":"tests/fixtures/ux/gsbiz_schluesseldienst_blitz.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"POST","path":"/ajaxsuche","response":"tests/fixtures/ux/ajaxsuche_seite2.json","status":200,"content_type":"application/json; charset=utf-8"}]
```

## Nicht gefunden

Unbekannte Branchen und Orte antworten mit HTTP 404 (nach Weiterleitung von
`/branchen/...` auf `/suche/...`), unbekannte `gsbiz`-Kennungen mit HTTP 410.
Das Werkzeug wertet das als Exit 1 mit dem nächsten Schritt
(`gelbeseiten branchen STICHWORT`) und nie als leere Trefferliste. Eine
Branche, die gar nicht existiert, endet mit Exit 2 und Vorschlägen; sie wird
nicht als „0 Treffer“ ausgegeben.
