# gelbeseiten-cli

Branchenbuch Gelbe Seiten im Terminal: Betriebe einer Branche in einem Ort
finden, filtern, Details ansehen, als vCard exportieren und neue Einträge
beobachten. Rein lesend, ohne Login.

## Schnellstart

```bash
pipx install git+https://github.com/smlfg/gelbeseiten-cli
gelbeseiten suche Zahnarzt Heilbronn --offen
gelbeseiten zeige 1
gelbeseiten suche Schlüsseldienst Stuttgart --min-sterne 4 --limit 5
```

`gelbeseiten suche` nimmt Branche und Ort als positionale Begriffe, nicht als
Slug oder ID. `zeige` und `vcard` nehmen die Nummer aus der zuletzt
angezeigten Suche oder einen Namen aus dieser Suche. Im Terminal ist die
Ausgabe lesbar; mit `--json` oder bei einer Pipe kommt genau ein JSON-Objekt.

## Weitere Befehle

```bash
gelbeseiten branchen zahn
gelbeseiten vcard 1 > eintrag.vcf
gelbeseiten watch Zahnarzt Heilbronn
gelbeseiten config ort Heilbronn
```

- `suche BRANCHE ORT [--offen] [--min-sterne 4] [--stadtteil NAME]
  [--sortierung bewertung|name|standard] [--limit N]`
- `zeige NR|NAME [--erster]`
- `vcard NR|NAME`
- `watch BRANCHE ORT`
- `branchen [STICHWORT]`
- `config ort ORT`

Filter werden vor `--limit` angewendet, Folgeseiten dafür nachgeladen.
`--limit` ist bei 200 gedeckelt. Abgefragt werden nur die von robots.txt
erlaubten Pfade `/branchen/<branche>/<ort>`, `/ajaxsuche` und `/gsbiz/<UUID>`;
die Freitextsuche unter `/suche` wird nicht benutzt.

## Konfiguration

Die Basis-URL lässt sich für Tests oder einen Fake-Server über
`GELBESEITEN_BASE_URL` überschreiben. Der Standardort liegt in der Config
unter `~/.config/gelbeseiten-cli/` (0600) und wird über
`gelbeseiten config ort Heilbronn` gesetzt. Der Watch-Zustand liegt unter
`~/.local/state/gelbeseiten-cli` (Ordner 0700, Datei 0600), der Cache unter
`~/.cache/gelbeseiten-cli` (0700). Es gibt höchstens einen Request pro Sekunde.

## Tests

```bash
python3 tests/harness/ux_check.py . --spec-only
```

Die UX-Spezifikation steht in [docs/UX.md](docs/UX.md), die Fixtures unter
`tests/fixtures/ux/`. `tests/harness/` wird unverändert aus dem Template
übernommen.

## Lizenz

MIT, Copyright smlfg.
