"""Test del profilo reale: statistiche, gradi, punti e asset PWA."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

import global_values
import settings
from route_constants import (
    MIN_POINTS_TO_ADD_BETA,
    POINTS_PER_ADDED_BETA,
    POINTS_PER_COMPLETED_ROUTE,
    POINTS_PER_CREATED_ROUTE,
)
from scripts.database_sql import sql_routes, sql_users
from utils import auth


def test_pwa_assets_and_palette_available(client):
    css = client.get("/static/css/palette.css").get_data(as_text=True)
    for index in range(1, 9):
        assert f"--user-color-{index}:" in css

    manifest = client.get("/static/icons/site.webmanifest").get_json()
    assert manifest["name"]
    assert manifest["start_url"] == "/"
    assert manifest["scope"] == "/"
    assert manifest["display"] == "standalone"

    for icon_id in range(8):
        assert client.get(f"/static/icons/profile/Icon_{icon_id}.png").status_code == 200
        color_manifest = client.get(
            f"/static/icons/site-color-{icon_id}.webmanifest"
        ).get_json()
        assert color_manifest["theme_color"].startswith("#")


def test_completing_route_awards_points_once(client, sample_user, sample_route):
    token = auth.issue_token(sample_user)
    headers = {"X-Auth-Token": token}
    today = datetime.now(timezone.utc).date().isoformat()

    first = client.post(
        "/backend_complete_route", json={"route_id": sample_route}, headers=headers
    )
    assert first.status_code == 200
    assert first.get_json()["points"] == POINTS_PER_COMPLETED_ROUTE

    second = client.post(
        "/backend_complete_route", json={"route_id": sample_route}, headers=headers
    )
    assert second.get_json()["points"] == POINTS_PER_COMPLETED_ROUTE

    completed = client.post(
        "/backend_get_completed", json={}, headers=headers
    ).get_json()["completed"]
    assert [route["route_id"] for route in completed] == [sample_route]
    assert completed[0]["route_grade"] == "6A"

    user = sql_users.get_user(global_values.get_connection(), sample_user)
    assert user["points"] == POINTS_PER_COMPLETED_ROUTE
    assert user["last_seen_date"] == today


def test_uncompleting_route_removes_completion_and_points(
    client, conn, sample_user, sample_route
):
    token = auth.issue_token(sample_user)
    headers = {"X-Auth-Token": token}
    assert client.post(
        "/backend_complete_route", json={"route_id": sample_route}, headers=headers
    ).get_json()["points"] == POINTS_PER_COMPLETED_ROUTE
    assert client.post(
        "/backend_login", json={"auth_token": token}
    ).status_code == 200

    view = client.get(f"/route_{sample_route}").get_data(as_text=True)
    assert 'name="uncompleteRoute"' in view
    assert "Segna come non completato" in view

    response = client.post(
        f"/route_{sample_route}",
        data={"uncompleteRoute": "1", "auth_token": token},
    )
    assert response.status_code == 302

    user = sql_users.get_user(conn, sample_user)
    assert user["serialized_completed_routes"] == []
    assert user["points"] == 0

    view = client.get(f"/route_{sample_route}").get_data(as_text=True)
    assert 'name="completeRoute"' in view
    assert "Segna come completato" in view
    assert 'name="uncompleteRoute"' not in view


def test_creating_route_awards_points(client, sample_user):
    token = auth.issue_token(sample_user)
    headers = {"X-Auth-Token": token}

    with client.session_transaction() as sess:
        sess["pending_image_url"] = "/static/uploads/test.png"
        sess["pending_holds"] = [
            {
                "x": 0.5,
                "y": 0.5,
                "size": 2,
                "progression_id": "start",
                "constraint_id": "normal",
            }
        ]

    response = client.post(
        "/save_route",
        data={
            "routeName": "Via punti creazione",
            "routeGrade": "6A",
            "routeDescription": "desc",
            "auth_token": token,
        },
        headers=headers,
    )
    assert response.status_code in (302, 303)

    user = sql_users.get_user(global_values.get_connection(), sample_user)
    assert user["points"] == POINTS_PER_CREATED_ROUTE


def test_adding_beta_awards_points(client, sample_user, sample_route):
    token = auth.issue_token(sample_user)
    headers = {"X-Auth-Token": token}
    payload = {"route_id": sample_route, "title": "Beta punti", "body": "Testo"}

    sql_users.edit_user(
        global_values.get_connection(),
        sample_user,
        {"points": MIN_POINTS_TO_ADD_BETA},
    )
    response = client.post("/backend_add_beta", json=payload, headers=headers)
    assert response.status_code == 200

    user = sql_users.get_user(global_values.get_connection(), sample_user)
    assert user["points"] == MIN_POINTS_TO_ADD_BETA + POINTS_PER_ADDED_BETA


def test_beta_gate_requires_points_or_admin(client, conn, sample_user, sample_route):
    token = auth.issue_token(sample_user)
    headers = {"X-Auth-Token": token}
    payload = {"route_id": sample_route, "title": "Beta", "body": "Testo"}

    sql_users.edit_user(conn, sample_user, {"points": MIN_POINTS_TO_ADD_BETA - 1})
    denied = client.post("/backend_add_beta", json=payload, headers=headers)
    assert denied.status_code == 403

    sql_users.edit_user(conn, sample_user, {"points": MIN_POINTS_TO_ADD_BETA})
    assert client.post("/backend_add_beta", json=payload, headers=headers).status_code == 200


def test_admin_can_add_beta_without_points(client, conn, sample_user, sample_route, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_USERS", (sample_user,))
    token = auth.issue_token(sample_user)
    headers = {"X-Auth-Token": token}
    payload = {"route_id": sample_route, "title": "Beta admin", "body": "Testo"}

    response = client.post("/backend_add_beta", json=payload, headers=headers)
    assert response.status_code == 200


@pytest.mark.parametrize("color_id", [0, 7])
def test_color_boundaries_are_persisted(client, sample_user, color_id):
    token = auth.issue_token(sample_user)
    response = client.post(
        "/backend_update_color",
        json={"color_id": color_id},
        headers={"X-Auth-Token": token},
    )
    assert response.status_code == 200
    assert response.get_json()["color_id"] == color_id
    user = sql_users.get_user(global_values.get_connection(), sample_user)
    assert user["user_color"] == str(color_id)


def test_profile_page_uses_server_data(client, sample_user, sample_route):
    token = auth.issue_token(sample_user)
    assert client.post("/backend_login", json={"auth_token": token}).status_code == 200

    html = client.get("/profile").get_data(as_text=True)
    assert "8C+" in html
    assert 'id="myRoutesList"' in html
    assert 'id="completedList"' in html
    assert "googleusercontent" not in html

    route = sql_routes.get_route(global_values.get_connection(), sample_route)
    assert route["route_grade"] == "6A"


def test_profile_shows_immutable_username_and_keeps_recovery(client, sample_user):
    token = auth.issue_token(sample_user)
    assert client.post("/backend_login", json={"auth_token": token}).status_code == 200

    html = client.get("/profile").get_data(as_text=True)
    assert f'<p class="username-value">{sample_user}</p>' in html
    assert "Aggiorna nome" not in html
    assert 'name="username-input"' not in html
    # Recupero e trasferimento non devono essere coinvolti dalla rimozione.
    assert "Codice per un altro dispositivo" in html
    assert "Recupera un profilo" in html


def test_profile_rejects_username_change_posts(client, sample_user):
    token = auth.issue_token(sample_user)
    response = client.post(
        "/profile", data={"username-input": "Altro", "auth_token": token}
    )
    assert response.status_code == 405
    assert sql_users.get_user(global_values.get_connection(), sample_user)["exist"]


@pytest.mark.parametrize(
    "payload",
    [{"limit": "abc"}, {"limit": -1}, {"limit": "1000"}, {"limit": []}],
)
def test_search_routes_rejects_invalid_limit(client, payload):
    response = client.post("/backend_search_routes", json=payload)
    assert response.status_code == 400
    assert response.get_json()["success"] is False


@pytest.mark.parametrize(
    "payload",
    [
        {"author": 123},
        {"name": {"x": 1}},
        {"grade": "6a"},
        {"grade": "99X"},
        {"author": "A" * 41},
    ],
)
def test_search_routes_rejects_invalid_filters(client, payload):
    response = client.post("/backend_search_routes", json=payload)
    assert response.status_code == 400
    assert response.get_json()["success"] is False


def test_search_routes_accepts_valid_filters(client, sample_user, sample_route):
    response = client.post(
        "/backend_search_routes",
        json={
            "author": sample_user,
            "name": "Via",
            "grade": "6A",
            "limit": 10,
            "excluded_ids": [],
        },
    )
    assert response.status_code == 200
    assert response.get_json()["success"] is True
    assert any(
        route["route_id"] == sample_route
        for route in response.get_json()["routes"]
    )
