"""Test della protezione del cron di pulizia."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import pytest

import settings


def test_cron_requires_secret_when_unconfigured(monkeypatch):
    monkeypatch.delenv("CRON_SECRET", raising=False)
    monkeypatch.setattr(settings, "CRON_SECRET", "")
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    assert cleanup.app.test_client().get("/api/database_cleanup").status_code == 401


def test_cron_rejects_wrong_secret(monkeypatch):
    monkeypatch.setattr(settings, "CRON_SECRET", "secret-corretto")
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    client = cleanup.app.test_client()
    assert (
        client.get(
            "/api/database_cleanup", headers={"Authorization": "Bearer sbagliato"}
        ).status_code
        == 401
    )


@pytest.mark.parametrize(
    "headers",
    [
        {"Authorization": "Bearer secret-corretto"},
        {"x-vercel-cron-secret": "secret-corretto"},
        {"x-cron-secret": "secret-corretto"},
        {"x-vercel-cron": "secret-corretto"},
    ],
)
def test_cron_accepts_supported_secret_headers(monkeypatch, headers):
    monkeypatch.setattr(settings, "CRON_SECRET", "secret-corretto")
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    monkeypatch.setattr(
        cleanup,
        "global_values",
        SimpleNamespace(load_database=lambda mode: None),
    )
    monkeypatch.setattr(cleanup, "database_cleanup", lambda: 0)

    response = cleanup.app.test_client().get("/api/database_cleanup", headers=headers)
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "cleanup_actions": 0}


def test_cron_rejects_wrong_literal_vercel_cron_header(monkeypatch):
    monkeypatch.setattr(settings, "CRON_SECRET", "secret-corretto")
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    response = cleanup.app.test_client().get(
        "/api/database_cleanup", headers={"x-vercel-cron": "sbagliato"}
    )
    assert response.status_code == 401


def test_valid_cron_header_wins_over_wrong_bearer(monkeypatch):
    monkeypatch.setattr(settings, "CRON_SECRET", "secret-corretto")
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    monkeypatch.setattr(
        cleanup,
        "global_values",
        SimpleNamespace(load_database=lambda mode: None),
    )
    monkeypatch.setattr(cleanup, "database_cleanup", lambda: 0)

    response = cleanup.app.test_client().get(
        "/api/database_cleanup",
        headers={
            "Authorization": "Bearer sbagliato",
            "x-vercel-cron": "secret-corretto",
        },
    )
    assert response.status_code == 200
