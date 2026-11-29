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


def test_database_cleanup_removes_orphans_and_ignores_missing_image_url(monkeypatch):
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    conn = object()
    deleted_routes: list[int] = []
    deleted_images: list[str] = []

    monkeypatch.setattr(cleanup.global_values, "get_connection", lambda: conn)
    monkeypatch.setattr(
        cleanup.image_handler,
        "list",
        lambda: ["https://cdn.example/A.jpg", "/static/kept.jpg"],
    )
    monkeypatch.setattr(
        cleanup.sql_routes,
        "get_all_routes",
        lambda connection: [
            {"route_id": 1, "image_url": "https://cdn.example/a.jpg"},
            {"route_id": 2, "image_url": "/static/orfana.jpg"},
            {"route_id": 3, "image_url": None},
        ],
    )
    monkeypatch.setattr(
        cleanup.sql_routes, "del_route", lambda connection, route_id: deleted_routes.append(route_id)
    )
    monkeypatch.setattr(
        cleanup.image_handler, "delete", lambda url: deleted_images.append(url)
    )

    assert cleanup.database_cleanup() == 2  # una route e un'immagine orfane
    assert deleted_routes == [2]
    assert deleted_images == ["/static/kept.jpg"]


def test_database_cleanup_does_not_delete_on_empty_image_listing(monkeypatch):
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    monkeypatch.setattr(cleanup.global_values, "get_connection", lambda: object())
    monkeypatch.setattr(cleanup.image_handler, "list", lambda: [])
    monkeypatch.setattr(
        cleanup.sql_routes,
        "get_all_routes",
        lambda connection: [{"route_id": 1, "image_url": "/static/a.jpg"}],
    )

    def forbidden_delete(connection, route_id):
        raise AssertionError("La pulizia deve essere annullata")

    monkeypatch.setattr(cleanup.sql_routes, "del_route", forbidden_delete)
    assert cleanup.database_cleanup() == 0


def test_database_cleanup_removes_orphan_images_without_routes(monkeypatch):
    import api.database_cleanup as cleanup

    importlib.reload(cleanup)
    deleted: list[str] = []
    monkeypatch.setattr(cleanup.global_values, "get_connection", lambda: object())
    monkeypatch.setattr(cleanup.image_handler, "list", lambda: ["/static/orfana.jpg"])
    monkeypatch.setattr(cleanup.sql_routes, "get_all_routes", lambda connection: [])
    monkeypatch.setattr(cleanup.image_handler, "delete", lambda url: deleted.append(url))

    assert cleanup.database_cleanup() == 1
    assert deleted == ["/static/orfana.jpg"]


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
