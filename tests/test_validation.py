"""Test di validazione input e autorizzazione a livello HTTP."""

from __future__ import annotations

from pathlib import Path

import global_values
import settings
from route_constants import POINTS_PER_COMPLETED_ROUTE
from scripts.database_sql import sql_routes, sql_users
from utils import auth

ROOT = Path(__file__).resolve().parents[1]
VALID_HOLD = {
    "x": 0.5,
    "y": 0.5,
    "size": 2,
    "progression_id": "start",
    "constraint_id": "normal",
}


def _login(client, username: str) -> str:
    token = auth.issue_token(username)
    assert client.post("/backend_login", json={"auth_token": token}).status_code == 200
    return token


def _set_creation_session(client, token: str) -> None:
    with client.session_transaction() as session:
        session["pending_image_url"] = "/static/test.jpg"
        session["pending_holds"] = [VALID_HOLD]
        session["auth_token"] = token


def test_save_route_rejects_missing_name_and_invalid_grade(client, sample_user):
    token = _login(client, sample_user)
    _set_creation_session(client, token)

    missing = client.post("/save_route", data={"auth_token": token})
    assert missing.status_code == 400
    assert "obbligatorio" in missing.get_data(as_text=True)

    bad_grade = client.post(
        "/save_route",
        data={"routeName": "Via", "routeGrade": "9Z", "auth_token": token},
    )
    assert bad_grade.status_code == 400
    assert "Grado non valido" in bad_grade.get_data(as_text=True)


def test_create_route_requires_at_least_one_hold(client, sample_user):
    token = _login(client, sample_user)
    with client.session_transaction() as session:
        session["pending_image_url"] = "/static/test.jpg"

    response = client.post(
        "/create_route", data={"jsonHolds": "[]", "auth_token": token}
    )
    assert response.status_code == 400
    assert "almeno una presa" in response.get_data(as_text=True)


def test_edit_route_rejects_invalid_values(client, sample_user, sample_route):
    token = _login(client, sample_user)
    conn = global_values.get_connection()
    before = sql_routes.get_route(conn, sample_route)

    empty = client.post(
        f"/edit_route_{sample_route}", data={"routeName": "  ", "auth_token": token}
    )
    assert empty.status_code == 400
    assert "Nome obbligatorio" in empty.get_data(as_text=True)

    bad_grade = client.post(
        f"/edit_route_{sample_route}",
        data={"routeName": "Via", "routeGrade": "9Z", "auth_token": token},
    )
    assert bad_grade.status_code == 400
    assert "Grado non valido" in bad_grade.get_data(as_text=True)
    assert sql_routes.get_route(conn, sample_route) == before


def test_complete_route_validates_payload_and_authorization(
    client, sample_user, sample_route
):
    payload = {"username": sample_user, "route_id": sample_route}
    assert client.post("/backend_complete_route", json=payload).status_code == 401

    headers = {"X-Auth-Token": _login(client, sample_user)}
    assert (
        client.post(
            "/backend_complete_route",
            json={"route_id": "non-un-numero"},
            headers=headers,
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/backend_complete_route", json={"route_id": 99999}, headers=headers
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/backend_complete_route",
            json={"username": "Altro", "route_id": sample_route},
            headers=headers,
        ).status_code
        == 403
    )

    valid = client.post("/backend_complete_route", json=payload, headers=headers)
    assert valid.status_code == 200
    data = valid.get_json()
    assert data["points"] == POINTS_PER_COMPLETED_ROUTE
    assert [item["route_id"] for item in data["completed"]] == [sample_route]


def test_login_rejects_invalid_tampered_and_expired_tokens(
    client, sample_user, monkeypatch
):
    monkeypatch.setattr(settings, "ALLOW_LEGACY_CLAIM", False)
    token = auth.issue_token(sample_user)

    for invalid in ("non-un-token", token[:-2] + "xx", None):
        response = client.post("/backend_login", json={"auth_token": invalid})
        assert response.status_code == 401
        assert response.get_json()["success"] is False

    monkeypatch.setattr(settings, "TOKEN_MAX_AGE", -1)
    expired = client.post("/backend_login", json={"auth_token": token})
    assert expired.status_code == 401


def test_logout_clears_session(client, sample_user):
    token = _login(client, sample_user)
    payload = {"username": sample_user}
    assert (
        client.post(
            "/backend_get_profile", json=payload, headers={"X-Auth-Token": token}
        ).status_code
        == 200
    )

    assert client.post("/backend_logout").status_code == 200
    assert client.post("/backend_get_profile", json=payload).status_code == 401


def test_view_route_delete_is_author_only(client, sample_user, sample_route):
    conn = global_values.get_connection()
    sql_users.add_user(conn, {"user_name": "Altro"})
    other_token = auth.issue_token("Altro")

    forbidden = client.post(
        f"/route_{sample_route}",
        data={"authorDelete": "1", "auth_token": other_token},
    )
    assert forbidden.status_code == 403
    assert sql_routes.get_route(conn, sample_route) is not None

    allowed = client.post(
        f"/route_{sample_route}",
        data={"authorDelete": "1", "auth_token": auth.issue_token(sample_user)},
    )
    assert allowed.status_code == 302
    assert sql_routes.get_route(conn, sample_route) is None


def test_get_completed_requires_auth_and_returns_only_own_routes(
    client, sample_user, sample_route
):
    conn = global_values.get_connection()
    sql_users.edit_completed_routes(conn, sample_user, [sample_route])

    assert client.post("/backend_get_completed", json={}).status_code == 401

    token = _login(client, sample_user)
    headers = {"X-Auth-Token": token}
    assert (
        client.post(
            "/backend_get_completed", json={"username": "Altro"}, headers=headers
        ).status_code
        == 403
    )

    response = client.post(
        "/backend_get_completed", json={"username": sample_user}, headers=headers
    )
    assert response.status_code == 200
    assert [item["route_id"] for item in response.get_json()["completed"]] == [
        sample_route
    ]


def test_js_sources_have_no_error_logging():
    for path in (ROOT / "static" / "js").rglob("*.js"):
        assert "console.error" not in path.read_text(encoding="utf-8"), path
