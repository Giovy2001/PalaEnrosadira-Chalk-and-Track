"""Test della pubblicazione di vie per conto di altri utenti da parte degli admin."""

from __future__ import annotations

import global_values
import settings
from route_constants import POINTS_PER_CREATED_ROUTE
from scripts.database_sql import sql_routes, sql_users
from utils import auth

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


def _add_user(conn, username: str) -> None:
    sql_users.add_user(conn, {"user_name": username, "user_color": 0})


def _route_named(name: str) -> dict | None:
    routes = sql_routes.get_all_routes(global_values.get_connection())
    return next((route for route in routes if route["route_name"] == name), None)


def test_admin_sees_author_selector_and_publishes_for_another_user(
    client, conn, monkeypatch
):
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))
    _add_user(conn, "Admin")
    _add_user(conn, "Target")
    token = _login(client, "Admin")
    _set_creation_session(client, token)

    html = client.get("/save_route").get_data(as_text=True)
    assert "Pubblica come" in html
    assert 'id="routeAuthor"' in html
    assert "La via e i punti saranno attribuiti" in html
    assert 'value="Target"' in html

    response = client.post(
        "/save_route", data={"routeName": "Via per Target", "author": "Target"}
    )
    assert response.status_code == 302

    route = _route_named("Via per Target")
    assert route is not None
    assert route["author"] == "Target"
    assert sql_users.get_user(conn, "Target")["points"] == POINTS_PER_CREATED_ROUTE
    assert sql_users.get_user(conn, "Admin")["points"] == 0


def test_admin_without_selection_publishes_as_self(client, conn, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))
    _add_user(conn, "Admin")
    token = _login(client, "Admin")
    _set_creation_session(client, token)

    response = client.post("/save_route", data={"routeName": "Via dell'admin"})
    assert response.status_code == 302
    route = _route_named("Via dell'admin")
    assert route is not None
    assert route["author"] == "Admin"


def test_admin_cannot_publish_for_unknown_user(client, conn, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))
    _add_user(conn, "Admin")
    token = _login(client, "Admin")
    _set_creation_session(client, token)

    response = client.post(
        "/save_route", data={"routeName": "Via non valida", "author": "Fantasma"}
    )
    assert response.status_code == 400
    assert "Utente selezionato non valido" in response.get_data(as_text=True)
    assert _route_named("Via non valida") is None


def test_non_admin_cannot_forge_author(client, conn, sample_user, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))
    _add_user(conn, "Target")
    token = _login(client, sample_user)
    _set_creation_session(client, token)

    html = client.get("/save_route").get_data(as_text=True)
    assert "Pubblica come" not in html
    assert 'id="routeAuthor"' not in html
    assert f"<strong>{sample_user}</strong>" in html

    response = client.post(
        "/save_route", data={"routeName": "Via falsificata", "author": "Target"}
    )
    assert response.status_code == 302
    route = _route_named("Via falsificata")
    assert route is not None
    assert route["author"] == sample_user
    assert sql_users.get_user(conn, sample_user)["points"] == POINTS_PER_CREATED_ROUTE
    assert sql_users.get_user(conn, "Target")["points"] == 0


def test_author_choices_are_sorted_case_insensitively(client, conn, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))
    for name in ("zeta", "Admin", "Alfa"):
        _add_user(conn, name)
    token = _login(client, "Admin")
    _set_creation_session(client, token)

    html = client.get("/save_route").get_data(as_text=True)
    assert html.index('value="Admin"') < html.index('value="Alfa"')
    assert html.index('value="Alfa"') < html.index('value="zeta"')
