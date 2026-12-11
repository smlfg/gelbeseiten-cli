from __future__ import annotations

from urllib.parse import urljoin

import pytest

from gelbeseiten.client import Response
from gelbeseiten.commands import _branch_response
from gelbeseiten.errors import NotFoundError, UsageError


class _StubClient:
    base_url = "https://www.gelbeseiten.de"

    def resolve(self, location: str, current_url: str) -> str:
        return urljoin(current_url, location)

    def get(self, path: str) -> Response:  # pragma: no cover - darf nicht passieren
        raise AssertionError(f"Nach Redirect auf /suche nicht weiter abfragen: {path}")


def _redirect_to_suche() -> Response:
    return Response(
        status=301,
        content_type="text/html",
        body=b"",
        url="https://www.gelbeseiten.de/branchen/zahnarzt/nirgendwofoo",
        location="https://www.gelbeseiten.de/suche/zahnarzt/nirgendwofoo",
    )


def test_redirect_auf_suche_mit_gueltiger_branche_ist_nicht_gefunden():
    with pytest.raises(NotFoundError) as excinfo:
        _branch_response(_StubClient(), _redirect_to_suche(), "Zahnarzt")
    assert excinfo.value.exit_code == 1
    assert excinfo.value.next_step


def test_redirect_auf_suche_mit_unbekannter_branche_ist_usage_fehler():
    with pytest.raises(UsageError) as excinfo:
        _branch_response(
            _StubClient(), _redirect_to_suche(), "Doesnotexist", known_branch=False
        )
    assert "Doesnotexist" in excinfo.value.message
    assert "gelbeseiten branchen" in excinfo.value.next_step
