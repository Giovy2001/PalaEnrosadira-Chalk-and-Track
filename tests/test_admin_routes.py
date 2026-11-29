"""Gli admin possono modificare ed eliminare le vie di qualsiasi utente."""

from __future__ import annotations

import json

import global_values
import settings
from scripts.database_sql import sql_betas, sql_holds, sql_routes, sql_users
from utils import auth

VALID_HOLD = {
    "x": 0.5,
    "y": 0.5,
    "size": 2,
    "progression_id": "start",
    "constraint_id": "normal",
}


def _login_admin(client, monkeypatch) -> str:
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))
    sql_users.add_user(
        global_values.get_connection(), {"user_name": "Admin", "user_color": 0}
    )
    token = auth.issue_token("Admin")
    assert client.post("/backend_login", json={"auth_token": token}).status_code == 200
    return token


def test_admin_sees_management_controls_on_foreign_route(
    client, sample_user, sample_route, monkeypatch
):
    _login_admin(client, monkeypatch)

    html = client.get(f"/route_{sample_route}").get_data(as_text=True)

    assert "Strumenti amministratore" in html
    assert 'name="authorName"' in html
    assert 'name="authorHolds"' in html
    assert 'name="authorArchive"' in html
    assert 'name="authorDelete"' in html
    assert "window.BETA_CAN_MANAGE = true" in html


def test_anonymous_does_not_see_management_controls(client, sample_route):
    html = client.get(f"/route_{sample_route}").get_data(as_text=True)

    assert "Strumenti amministratore" not in html
    assert 'name="authorDelete"' not in html
    assert "window.BETA_CAN_MANAGE = false" in html


def test_admin_can_edit_metadata_of_foreign_route(
    client, sample_user, sample_route, monkeypatch
):
    _login_admin(client, monkeypatch)
    conn = global_values.get_connection()

    edit_page = client.get(f"/edit_route_{sample_route}").get_data(as_text=True)
    # In modifica l'autore resta quello originale: niente select vuota "Pubblica come".
    assert 'id="routeAuthor"' not in edit_page
    assert f"<strong>{sample_user}</strong>" in edit_page

    response = client.post(
        f"/edit_route_{sample_route}",
        data={
            "routeName": "Via ritoccata dall'admin",
            "routeGrade": "7A",
            "routeDescription": "Descrizione aggiornata",
        },
    )
    assert response.status_code == 302

    route = sql_routes.get_route(conn, sample_route)
    assert route["route_name"] == "Via ritoccata dall'admin"
    assert route["route_grade"] == "7A"
    assert route["route_description"] == "Descrizione aggiornata"
    assert route["author"] == sample_user


def test_admin_can_edit_holds_of_foreign_route(
    client, sample_user, sample_route, monkeypatch
):
    token = _login_admin(client, monkeypatch)
    conn = global_values.get_connection()

    response = client.post(
        f"/edit_holds_{sample_route}",
        data={"jsonHolds": json.dumps([VALID_HOLD]), "auth_token": token},
    )
    assert response.status_code == 302
    assert len(sql_holds.get_holds(conn, sample_route)) == 1


def test_admin_can_delete_foreign_route(client, sample_user, sample_route, monkeypatch):
    token = _login_admin(client, monkeypatch)
    conn = global_values.get_connection()

    response = client.post(
        f"/route_{sample_route}",
        data={"authorDelete": "1", "auth_token": token},
    )
    assert response.status_code == 302
    assert sql_routes.get_route(conn, sample_route) is None


def test_admin_can_manage_betas_on_foreign_route(
    client, sample_user, sample_route, monkeypatch
):
    token = _login_admin(client, monkeypatch)
    conn = global_values.get_connection()
    beta_id = sql_betas.add_beta(
        conn, sample_route, {"title": "Beta originale", "body": "Testo"}
    )
    headers = {"X-Auth-Token": token}

    edited = client.post(
        "/backend_edit_beta",
        json={
            "route_id": sample_route,
            "beta_id": beta_id,
            "title": "Beta dell'admin",
            "body": "Testo aggiornato",
        },
        headers=headers,
    )
    assert edited.status_code == 200
    assert sql_betas.get_beta(conn, beta_id)["title"] == "Beta dell'admin"

    deleted = client.post(
        "/backend_del_beta",
        json={"route_id": sample_route, "beta_id": beta_id},
        headers=headers,
    )
    assert deleted.status_code == 200
    assert sql_betas.get_betas(conn, sample_route) == []


def test_non_admin_still_cannot_edit_or_delete_foreign_route(
    client, sample_user, sample_route, monkeypatch
):
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))
    conn = global_values.get_connection()
    sql_users.add_user(conn, {"user_name": "Altro", "user_color": 0})
    other_token = auth.issue_token("Altro")

    assert (
        client.get(
            f"/edit_route_{sample_route}", headers={"X-Auth-Token": other_token}
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/edit_route_{sample_route}",
            data={"routeName": "hack", "auth_token": other_token},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/route_{sample_route}",
            data={"authorDelete": "1", "auth_token": other_token},
        ).status_code
        == 403
    )
    assert sql_routes.get_route(conn, sample_route) is not None
