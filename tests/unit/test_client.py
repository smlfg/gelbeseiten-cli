from __future__ import annotations

from types import SimpleNamespace

import pytest

from gelbeseiten.client import Client
from gelbeseiten.errors import UsageError


def test_ungueltige_basis_url_ist_usage_fehler(monkeypatch):
    monkeypatch.setenv("GELBESEITEN_BASE_URL", "gelbeseiten.de")
    with pytest.raises(UsageError):
        Client()


def test_get_und_cache(tmp_path, monkeypatch):
    client = Client("http://127.0.0.1:9", cache_root=tmp_path)
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url))
        return SimpleNamespace(
            status_code=200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            content=b"<html><body>ok</body></html>",
        )

    monkeypatch.setattr(client.session, "request", fake_request)
    first = client.get("/branchen/zahnarzt/heilbronn")
    second = client.get("/branchen/zahnarzt/heilbronn")
    assert first.text.strip().endswith("ok</body></html>")
    assert second.from_cache is True
    assert len(calls) == 1

    third = client.get("/branchen/zahnarzt/heilbronn", use_cache=False)
    assert third.from_cache is False
    assert len(calls) == 2


def test_post_wird_nicht_gecacht(tmp_path, monkeypatch):
    client = Client("http://127.0.0.1:9", cache_root=tmp_path)
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append(method)
        return SimpleNamespace(
            status_code=200,
            headers={"Content-Type": "application/json"},
            content=b"{}",
        )

    monkeypatch.setattr(client.session, "request", fake_request)
    client.post("/ajaxsuche", {"position": "7"})
    client.post("/ajaxsuche", {"position": "7"})
    assert calls == ["POST", "POST"]
