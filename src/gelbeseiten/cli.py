"""argparse-CLI für gelbeseiten mit festem Fehler- und Ausgabevertrag."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .commands import (
    cmd_branchen,
    cmd_config,
    cmd_suche,
    cmd_vcard,
    cmd_watch,
    cmd_zeige,
)
from .errors import GelbeseitenError, SourceError, UsageError


class _Parser(argparse.ArgumentParser):
    def error(self, message):  # noqa: ANN001
        raise UsageError(message, f"{self.prog} --help")


def _add_json_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Genau ein JSON-Objekt ausgeben (auch im Terminal).",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="gelbeseiten",
        description="Branchenbuch Gelbe Seiten im Terminal: suchen, Details, vCard, Watch.",
    )
    _add_json_option(parser)
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command", metavar="BEFEHL")

    suche = subparsers.add_parser(
        "suche",
        help="Betriebe einer Branche in einem Ort suchen",
        description="Sucht Betriebe einer Branche in einem Ort.",
    )
    _add_json_option(suche)
    suche.add_argument("branche", help="Branche als Name, z. B. Zahnarzt")
    suche.add_argument("ort", nargs="?", help="Ort, z. B. Heilbronn (sonst Standardort)")
    suche.add_argument("--offen", action="store_true", help="Nur gerade geöffnete Treffer")
    suche.add_argument("--min-sterne", dest="min_sterne", metavar="N", help="Mindestbewertung 0–5")
    suche.add_argument("--stadtteil", metavar="NAME", help="Nur dieser Stadtteil")
    suche.add_argument(
        "--sortierung",
        metavar="ART",
        help="Sortierung: bewertung, name oder standard",
    )
    suche.add_argument("--limit", metavar="N", help="Höchstens N Treffer (1–200, Standard 20)")
    suche.set_defaults(func=cmd_suche)

    zeige = subparsers.add_parser(
        "zeige",
        help="Details eines Eintrags aus der letzten Suche anzeigen",
        description="Zeigt Details eines Eintrags aus der letzten Suche.",
    )
    _add_json_option(zeige)
    zeige.add_argument("ziel", help="Nummer aus der letzten Liste oder Name/Teilname")
    zeige.add_argument("--erster", action="store_true", help="Bei Mehrdeutigkeit den ersten Treffer nehmen")
    zeige.set_defaults(func=cmd_zeige)

    vcard = subparsers.add_parser(
        "vcard",
        help="Eintrag aus der letzten Suche als vCard ausgeben",
        description="Schreibt eine vCard 3.0 nach stdout.",
    )
    _add_json_option(vcard)
    vcard.add_argument("ziel", help="Nummer aus der letzten Liste oder Name/Teilname")
    vcard.add_argument("--erster", action="store_true", help="Bei Mehrdeutigkeit den ersten Treffer nehmen")
    vcard.set_defaults(func=cmd_vcard)

    watch = subparsers.add_parser(
        "watch",
        help="Neue Einträge einer gespeicherten Suche seit dem letzten Aufruf",
        description="Vergleicht eine Suche mit dem gespeicherten Stand.",
    )
    _add_json_option(watch)
    watch.add_argument("branche", help="Branche als Name, z. B. Zahnarzt")
    watch.add_argument("ort", nargs="?", help="Ort, z. B. Heilbronn (sonst Standardort)")
    watch.set_defaults(func=cmd_watch)

    branchen = subparsers.add_parser(
        "branchen",
        help="Branchen aus der Sitemap auflisten",
        description="Listet Branchen, optional gefiltert nach einem Stichwort.",
    )
    _add_json_option(branchen)
    branchen.add_argument("stichwort", nargs="?", help="Optionaler Suchbegriff, z. B. zahn")
    branchen.set_defaults(func=cmd_branchen)

    config = subparsers.add_parser(
        "config",
        help="Standardort anzeigen oder setzen",
        description="Zeigt die Konfiguration oder setzt den Standardort.",
    )
    _add_json_option(config)
    config.add_argument("aktion", nargs="?", help="Aktion, z. B. ort")
    config.add_argument("wert", nargs="?", help="Wert, z. B. Heilbronn")
    config.set_defaults(func=cmd_config)

    return parser


def _emit_error(error: GelbeseitenError, want_json: bool) -> int:
    if want_json:
        payload = {"fehler": error.message, "naechster_schritt": error.next_step}
        sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    else:
        print(f"Fehler: {error.message}", file=sys.stderr)
        print(f"Nächster Schritt: {error.next_step}", file=sys.stderr)
    return error.exit_code


def main(argv: list[str] | None = None) -> int:
    args_list = list(sys.argv[1:] if argv is None else argv)
    want_json = "--json" in args_list or not sys.stdout.isatty()
    try:
        parser = build_parser()
        args = parser.parse_args(args_list)
        if not getattr(args, "command", None):
            parser.print_help()
            return 0
        args.json = bool(getattr(args, "json", False))
        return args.func(args)
    except GelbeseitenError as error:
        return _emit_error(error, want_json)
    except KeyboardInterrupt:
        return _emit_error(
            UsageError("Abgebrochen (Strg+C).", "Aufruf erneut starten oder --help lesen."),
            want_json,
        )
    except EOFError:
        return _emit_error(
            UsageError("Eingabe abgebrochen.", "Aufruf erneut starten oder --help lesen."),
            want_json,
        )
    except BrokenPipeError:
        return 0
    except Exception as error:  # noqa: BLE001 - niemals Traceback nach außen
        return _emit_error(
            SourceError(
                f"Unerwarteter Fehler: {error.__class__.__name__}: {error}",
                "Erneut versuchen; bei Wiederholung gelbeseiten --help lesen.",
            ),
            want_json,
        )
