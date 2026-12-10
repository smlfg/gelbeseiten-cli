"""Fehlerklassen mit festen Exit-Codes."""

from __future__ import annotations


class GelbeseitenError(Exception):
    """Basisfehler: kurze Meldung plus konkreter nächster Schritt."""

    exit_code = 3

    def __init__(self, message: str, next_step: str):
        super().__init__(message)
        self.message = message
        self.next_step = next_step


class NotFoundError(GelbeseitenError):
    """Dienst kennt den Eintrag/Ort nicht (404, 410, Redirect, falscher Inhalt)."""

    exit_code = 1


class UsageError(GelbeseitenError):
    """Aufruf- oder Eingabefehler (unbekannte Branche, ungültiger Filter)."""

    exit_code = 2


class SourceError(GelbeseitenError):
    """Netz- oder Quellfehler (Timeout, 5xx, kaputte oder unerwartete Antwort)."""

    exit_code = 3

    def __init__(self, message: str, next_step: str):
        super().__init__(message, next_step)
        self.exit_code = 3
