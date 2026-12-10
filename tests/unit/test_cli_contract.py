from __future__ import annotations

import json

import pytest

from gelbeseiten import __version__
from gelbeseiten.cli import main


def test_version_exit0(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])
    assert excinfo.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_help_exit0(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["--help"])
    assert excinfo.value.code == 0
    assert "suche" in capsys.readouterr().out


def test_ohne_befehl_zeigt_hilfe(capsys):
    assert main([]) == 0
    assert "BEFEHL" in capsys.readouterr().out


def test_fehler_mit_json_genau_ein_objekt(capsys):
    assert main(["--json", "suche"]) == 2
    text = capsys.readouterr().out
    assert "Traceback" not in text
    payload = json.loads(text)
    assert payload["fehler"]
    assert payload["naechster_schritt"]


@pytest.mark.parametrize(
    "args",
    [
        ["suche", "Zahnarzt", "Filterstadt", "--min-sterne", "9", "--json"],
        ["suche", "Zahnarzt", "Filterstadt", "--sortierung", "beliebt", "--json"],
        ["suche", "Zahnarzt", "Filterstadt", "--limit", "0", "--json"],
        ["gibtsnicht", "--json"],
    ],
)
def test_usage_fehler_sind_exit2_ohne_traceback(args, capsys):
    assert main(args) == 2
    text = capsys.readouterr().out
    assert "Traceback" not in text
    payload = json.loads(text)
    assert payload["naechster_schritt"]
    assert payload.get("anzahl") != 0


def test_config_zeigt_json_ohne_netz(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    assert main(["--json", "config"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ort"] is None
    assert payload["pfad"].endswith("config.json")


def test_config_setzt_ort(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    assert main(["--json", "config", "ort", "Heilbronn"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ort"] == "Heilbronn"
    from pathlib import Path

    path = Path(payload["pfad"])
    assert path.is_file()
    assert oct(path.stat().st_mode & 0o777) == "0o600"
