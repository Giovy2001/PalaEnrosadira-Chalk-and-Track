"""Test della protezione e della logica del cron di pulizia."""

from __future__ import annotations

import importlib
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

import settings


def _iso(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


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


def _stubs(monkeypatch, cleanup, items, routes=None, drafts=None):
    deleted_images: list[str] = []
    deleted_drafts: list[int] = []
    deleted_routes: list[int] = []

    monkeypatch.setattr(cleanup.global_values, "get_connection", lambda: object())
    monkeypatch.setattr(cleanup.image_handler, "list_items", lambda: items)
    monkeypatch.setattr(
        cleanup.sql_routes, "get_all_routes", lambda connection: routes or []
    )
    monkeypatch.setattr(
        cleanup.sql_pending, "get_all", lambda connection: drafts or []
    )
    monkeypatch.setattr(
        cleanup.image_handler, "delete", lambda url: deleted_images.append(url)
    )
    monkeypatch.setattr(
        cleanup.sql_pending,
        "delete",
        lambda connection, draft_id: deleted_drafts.append(draft_id),
    )
    monkeypatch.setattr(
        cleanup.sql_routes,
        "del_route",
        lambda connection, route_id: deleted_routes.append(route_id),
    )
    return deleted_images, deleted_drafts, deleted_routes


def test_database_cleanup_keeps_route_images_and_removes_old_orphans(monkeypatch):
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    items = [
        {"url": "https://cdn.example/A.jpg", "uploaded_at": _iso(10)},
        {"url": "https://cdn.example/old.jpg", "uploaded_at": _iso(10)},
    ]
    routes = [{"route_id": 1, "image_url": "https://cdn.example/a.jpg"}]
    images, drafts, deleted_routes = _stubs(monkeypatch, cleanup, items, routes)

    assert cleanup.database_cleanup() == 1
    assert images == ["https://cdn.example/old.jpg"]
    assert drafts == []
    assert deleted_routes == []


def test_database_cleanup_keeps_recent_orphans(monkeypatch):
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    items = [{"url": "https://cdn.example/recente.jpg", "uploaded_at": _iso(1)}]
    images, drafts, _ = _stubs(monkeypatch, cleanup, items)

    assert cleanup.database_cleanup() == 0
    assert images == []
    assert drafts == []


def test_database_cleanup_ignores_orphans_without_upload_date(monkeypatch):
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    images, _, _ = _stubs(
        monkeypatch, cleanup, [{"url": "https://cdn.example/senza-data.jpg"}]
    )

    assert cleanup.database_cleanup() == 0
    assert images == []


def test_database_cleanup_expires_old_drafts(monkeypatch):
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    url = "https://cdn.example/bozza.jpg"
    items = [{"url": url, "uploaded_at": _iso(10)}]
    drafts = [{"draft_id": 7, "author": "T", "image_url": url, "created_at": _iso(10)}]
    images, deleted_drafts, _ = _stubs(monkeypatch, cleanup, items, drafts=drafts)

    assert cleanup.database_cleanup() == 1
    assert deleted_drafts == [7]
    assert images == [url]


def test_database_cleanup_keeps_recent_drafts(monkeypatch):
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    url = "https://cdn.example/bozza-recente.jpg"
    items = [{"url": url, "uploaded_at": _iso(1)}]
    drafts = [{"draft_id": 7, "author": "T", "image_url": url, "created_at": _iso(1)}]
    images, deleted_drafts, _ = _stubs(monkeypatch, cleanup, items, drafts=drafts)

    assert cleanup.database_cleanup() == 0
    assert images == []
    assert deleted_drafts == []


def test_database_cleanup_keeps_finalized_image_of_expired_draft(monkeypatch):
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    url = "https://cdn.example/finalizzata.jpg"
    items = [{"url": url, "uploaded_at": _iso(10)}]
    routes = [{"route_id": 1, "image_url": url}]
    drafts = [{"draft_id": 7, "author": "T", "image_url": url, "created_at": _iso(10)}]
    images, deleted_drafts, _ = _stubs(
        monkeypatch, cleanup, items, routes, drafts
    )

    assert cleanup.database_cleanup() == 1
    assert deleted_drafts == [7]
    assert images == []


def test_database_cleanup_does_not_delete_on_empty_image_listing(monkeypatch):
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    routes = [{"route_id": 1, "image_url": "/static/a.jpg"}]
    images, drafts, deleted_routes = _stubs(monkeypatch, cleanup, [], routes)

    assert cleanup.database_cleanup() == 0
    assert images == []
    assert drafts == []
    assert deleted_routes == []


def test_database_cleanup_aborts_on_incomplete_listing(monkeypatch):
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    monkeypatch.setattr(cleanup.global_values, "get_connection", lambda: object())
    monkeypatch.setattr(
        cleanup.image_handler,
        "list_items",
        lambda: (_ for _ in ()).throw(RuntimeError("paginazione incompleta")),
    )
    monkeypatch.setattr(
        cleanup.image_handler,
        "delete",
        lambda url: pytest.fail("Nessuna cancellazione attesa"),
    )

    assert cleanup.database_cleanup() == 0


def test_cron_forces_remote_mode_and_reports_actions(monkeypatch):
    monkeypatch.setattr(settings, "CRON_SECRET", "secret-corretto")
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    modes: list[str] = []
    monkeypatch.setattr(
        cleanup.global_values, "load_database", lambda mode: modes.append(mode)
    )
    monkeypatch.setattr(cleanup, "database_cleanup", lambda: 3)

    response = cleanup.app.test_client().get(
        "/api/database_cleanup", headers={"Authorization": "Bearer secret-corretto"}
    )
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "cleanup_actions": 3}
    assert modes == ["turso"]
