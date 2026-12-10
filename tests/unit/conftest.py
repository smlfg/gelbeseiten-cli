"""Unit-Tests dürfen nur Loopback erreichen (kein echter Netzverkehr)."""

from __future__ import annotations

import socket

import pytest


@pytest.fixture(autouse=True)
def block_external_network(monkeypatch):
    original_connect = socket.socket.connect

    def guarded(self, address):
        host = address[0] if isinstance(address, tuple) else str(address)
        if host not in {"127.0.0.1", "::1", "localhost", "0.0.0.0"}:
            raise AssertionError(f"Externer Netzwerkzugriff im Unit-Test geblockt: {host}")
        return original_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded)
