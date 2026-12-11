from __future__ import annotations

import pytest

from gelbeseiten.branches import (
    branch_or_fail,
    matching_branches,
    resolve_branch,
    suggest_branches,
)
from gelbeseiten.errors import UsageError

SLUGS = [
    "zahnarzt",
    "schlüsseldienst",
    "pizzerien",
    "friseur",
    "museum",
    "bibliothek",
]


@pytest.mark.parametrize(
    "term,expected",
    [
        ("Zahnarzt", "zahnarzt"),
        ("Zahnärzte", "zahnarzt"),
        ("zahnaerzte", "zahnarzt"),
        ("Schlüsseldienst", "schlüsseldienst"),
        ("schluesseldienst", "schlüsseldienst"),
        ("Pizzeria", "pizzerien"),
        ("Friseure", "friseur"),
        ("Museen", "museum"),
        ("Bücherei", "bibliothek"),
        ("zahn", "zahnarzt"),
    ],
)
def test_resolve_branch(term, expected):
    assert resolve_branch(term, SLUGS) == expected


def test_resolve_branch_unknown():
    assert resolve_branch("quatschxyzding", SLUGS) is None


def test_branch_or_fail_nennt_naechsten_schritt():
    with pytest.raises(UsageError) as excinfo:
        branch_or_fail("quatschxyzding", SLUGS)
    assert "gelbeseiten branchen" in excinfo.value.next_step


def test_matching_branches_filtert():
    assert matching_branches("zahn", SLUGS) == ["zahnarzt"]
    assert matching_branches("pizzeria", SLUGS) == ["pizzerien"]


def test_matching_branches_ignoriert_aehnliche_fremdbranche():
    slugs = ["zahnarzt", "hno arzt", "hno-arzt", "schlüsseldienst"]
    assert matching_branches("zahnarzt", slugs) == ["zahnarzt"]
    assert matching_branches("zahnärzte", slugs) == ["zahnarzt"]


def test_suggest_branches_tippfehler():
    suggestions = suggest_branches("Zahnazt", SLUGS)
    assert "Zahnarzt" in suggestions
