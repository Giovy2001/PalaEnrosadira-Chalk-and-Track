"""Archiviazione delle vie: flag, permessi e foto in bianco e nero."""

from __future__ import annotations

import settings
from scripts.database_sql import sql_routes, sql_users
from utils import auth


def _login(client, username: str) -> str:
    token = auth.issue_token(username)
    assert client.post("/backend_login", json={"auth_token": token}).status_code == 200
    return token


def test_new_routes_are_not_archived(conn, sample_route):
    assert sql_routes.get_route(conn, sample_route)["archived"] is False


def test_author_can_archive_and_restore_route(client, conn, sample_user, sample_route):
    token = _login(client, sample_user)
    url = f"/route_{sample_route}"

    response = client.post(url, data={"authorArchive": "1", "auth_token": token})
    assert response.status_code == 302
    assert sql_routes.get_route(conn, sample_route)["archived"] is True

    html = client.get(url).get_data(as_text=True)
    assert 'id="routeImage" class="is-archived"' in html
    assert 'name="authorArchive" class="btn btn--warning"' in html
    assert html.index('name="authorArchive"') < html.index('name="authorDelete"')
    assert "Segna come completato" not in html

    response = client.post(url, data={"authorArchive": "1", "auth_token": token})
    assert response.status_code == 302
    assert sql_routes.get_route(conn, sample_route)["archived"] is False


def test_archived_routes_leave_explore_but_stay_in_archive(
    client, conn, sample_route
):
    sql_routes.edit_route(conn, sample_route, {"archived": 1})

    explore = client.get("/").get_data(as_text=True)
    assert "Via di prova" not in explore

    archive = client.get("/archive").get_data(as_text=True)
    assert "Via di prova" in archive
    assert "route-card--archived" in archive


def test_admin_can_archive_foreign_route(client, conn, sample_route, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))
    sql_users.add_user(conn, {"user_name": "Admin", "user_color": 0})
    token = _login(client, "Admin")

    response = client.post(
        f"/route_{sample_route}", data={"authorArchive": "1", "auth_token": token}
    )
    assert response.status_code == 302
    assert sql_routes.get_route(conn, sample_route)["archived"] is True


def test_other_user_cannot_archive_route(client, conn, sample_route):
    sql_users.add_user(conn, {"user_name": "Altro", "user_color": 0})
    token = _login(client, "Altro")

    response = client.post(
        f"/route_{sample_route}", data={"authorArchive": "1", "auth_token": token}
    )
    assert response.status_code == 403
    assert sql_routes.get_route(conn, sample_route)["archived"] is False


def test_anonymous_cannot_archive_route(client, conn, sample_route):
    response = client.post(
        f"/route_{sample_route}", data={"authorArchive": "1"}
    )
    assert response.status_code == 401
    assert sql_routes.get_route(conn, sample_route)["archived"] is False


def test_completing_an_archived_route_is_rejected(client, conn, sample_user, sample_route):
    token = _login(client, sample_user)
    sql_routes.edit_route(conn, sample_route, {"archived": 1})

    response = client.post(
        f"/route_{sample_route}", data={"completeRoute": "1", "auth_token": token}
    )
    assert response.status_code == 400
