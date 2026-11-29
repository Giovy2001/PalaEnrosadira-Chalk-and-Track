"""Test della pagina admin di gestione utenti (unione account)."""

from __future__ import annotations

import pytest

import global_values
import settings
from route_constants import POINTS_PER_CREATED_ROUTE
from scripts.database_sql import sql_access, sql_pending, sql_routes, sql_users
from utils import auth

VALID_HOLD = {
    "x": 0.5,
    "y": 0.5,
    "size": 2,
    "progression_id": "start",
    "constraint_id": "normal",
}


def _login_admin(client, monkeypatch) -> None:
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))
    conn = global_values.get_connection()
    sql_users.add_user(conn, {"user_name": "Admin", "user_color": 0})
    token = auth.issue_token("Admin")
    assert client.post("/backend_login", json={"auth_token": token}).status_code == 200


def _add_user(conn, name: str, color: int = 0) -> None:
    sql_users.add_user(conn, {"user_name": name, "user_color": color})


def _add_route(conn, author: str, name: str) -> int:
    return sql_routes.add_route(
        conn,
        {
            "route_name": name,
            "author": author,
            "route_grade": "6A",
            "route_description": "Descrizione",
            "image_url": "/static/test.jpg",
        },
        [VALID_HOLD],
    )


def test_profile_offers_both_admin_shortcuts(client, monkeypatch):
    _login_admin(client, monkeypatch)

    html = client.get("/profile").get_data(as_text=True)

    assert "Richieste di recupero" in html
    assert "Gestione utenti" in html
    assert "/admin/users" in html
    assert 'class="btn profile-admin-link profile-admin-link--users"' in html
    assert html.count('<i class="fa-solid fa-shield-halved"') >= 2
    assert html.count('<i class="fa-solid fa-arrow-right"') >= 2


def test_user_management_is_admin_only(client, sample_user, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))
    headers = {"X-Auth-Token": auth.issue_token(sample_user)}

    assert client.get("/admin/users", headers=headers).status_code == 403
    assert (
        client.post(
            "/admin/users",
            headers=headers,
            data={"source": "A", "target": "B", "confirm": "1"},
        ).status_code
        == 403
    )


def test_merge_transfers_routes_points_completed_and_drafts(client, conn, monkeypatch):
    _login_admin(client, monkeypatch)
    _add_user(conn, "Source", 3)
    _add_user(conn, "Target", 5)
    route_id = _add_route(conn, "Source", "Via da trasferire")
    sql_users.add_points(conn, "Source", POINTS_PER_CREATED_ROUTE)
    sql_users.edit_completed_routes(conn, "Source", [route_id])
    sql_pending.add(conn, "Source", "/static/draft.jpg")
    sql_access.create_code(conn, "Source", sql_access.KIND_TRANSFER, 3600)

    response = client.post(
        "/admin/users",
        data={"source": "Source", "target": "Target", "confirm": "1"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/users?merged=Source&into=Target")

    assert sql_users.get_user(conn, "Source") == {"exist": False}
    target = sql_users.get_user(conn, "Target")
    assert target["points"] == POINTS_PER_CREATED_ROUTE
    assert target["serialized_completed_routes"] == [route_id]
    assert target["user_color"] == "5"
    assert sql_routes.get_route(conn, route_id)["author"] == "Target"
    assert [draft["author"] for draft in sql_pending.get_for_author(conn, "Target")] == [
        "Target"
    ]
    assert sql_pending.get_for_author(conn, "Source") == []
    assert sql_access.count_active_codes(conn, "Source", sql_access.KIND_TRANSFER) == 0


def test_merge_marks_completed_routes_as_done_in_target(client, conn, monkeypatch):
    _login_admin(client, monkeypatch)
    _add_user(conn, "Source")
    _add_user(conn, "Target")
    first = _add_route(conn, "Source", "Via completata")
    second = _add_route(conn, "Target", "Via già completata")
    sql_users.edit_completed_routes(conn, "Source", [first])
    sql_users.edit_completed_routes(conn, "Target", [second])

    response = client.post(
        "/admin/users",
        data={"source": "Source", "target": "Target", "confirm": "1"},
    )

    assert response.status_code == 302
    assert sql_users.get_user(conn, "Target")["serialized_completed_routes"] == [
        second,
        first,
    ]


def test_deleted_username_becomes_available_again(client, conn, monkeypatch):
    _login_admin(client, monkeypatch)
    _add_user(conn, "Old")
    _add_user(conn, "New")

    assert (
        client.post(
            "/admin/users",
            data={"source": "Old", "target": "New", "confirm": "1"},
        ).status_code
        == 302
    )
    assert client.post("/create_user", data={"username-input": "Old"}).status_code == 302
    assert sql_users.get_user(conn, "Old")["exist"] is True


def test_admin_cannot_delete_own_account(client, conn, monkeypatch):
    _login_admin(client, monkeypatch)
    _add_user(conn, "Target")

    response = client.post(
        "/admin/users",
        data={"source": "Admin", "target": "Target", "confirm": "1"},
    )

    assert response.status_code == 400
    assert "Non puoi eliminare il tuo account" in response.get_data(as_text=True)
    assert sql_users.get_user(conn, "Admin")["exist"] is True


@pytest.mark.parametrize(
    ("source", "target", "message"),
    [
        ("Source", "Source", "due account diversi"),
        ("Ghost", "Target", "non esiste"),
    ],
)
def test_merge_rejects_invalid_accounts(
    client, conn, monkeypatch, source, target, message
):
    _login_admin(client, monkeypatch)
    _add_user(conn, "Source")
    _add_user(conn, "Target")

    response = client.post(
        "/admin/users",
        data={"source": source, "target": target, "confirm": "1"},
    )

    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    assert sql_users.get_user(conn, "Source")["exist"] is True
    assert sql_users.get_user(conn, "Target")["exist"] is True


def test_reused_username_does_not_accept_the_old_token(client, conn, monkeypatch):
    _login_admin(client, monkeypatch)
    _add_user(conn, "Old")
    _add_user(conn, "New")
    old_token = auth.issue_token("Old")
    assert auth.verify_token(old_token) == "Old"

    assert (
        client.post(
            "/admin/users",
            data={"source": "Old", "target": "New", "confirm": "1"},
        ).status_code
        == 302
    )
    assert auth.verify_token(old_token) is None

    assert client.post("/create_user", data={"username-input": "Old"}).status_code == 302
    assert auth.verify_token(old_token) is None


def test_merge_requires_explicit_confirmation(client, conn, monkeypatch):
    _login_admin(client, monkeypatch)
    _add_user(conn, "Source")
    _add_user(conn, "Target")

    response = client.post(
        "/admin/users", data={"source": "Source", "target": "Target"}
    )

    assert response.status_code == 400
    assert "Operazione non confermata" in response.get_data(as_text=True)
    assert sql_users.get_user(conn, "Source")["exist"] is True
