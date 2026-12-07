"""Test delle foto aggiuntive (parti) di un blocco."""

from __future__ import annotations

from route_constants import MIN_POINTS_TO_ADD_BETA
from scripts.database_sql import sql_holds, sql_routes, sql_users
from utils import auth

VALID_HOLD = {
    "x": 0.5,
    "y": 0.5,
    "size": 2,
    "progression_id": "start",
    "constraint_id": "normal",
}


def _add_part(conn, parent_id: int, image_url: str = "/static/part.jpg") -> int:
    parent = sql_routes.get_route(conn, parent_id)
    return sql_routes.add_route(
        conn,
        {
            "route_name": parent["route_name"],
            "author": parent["author"],
            "route_grade": parent["route_grade"],
            "route_description": parent["route_description"],
            "image_url": image_url,
        },
        [VALID_HOLD],
        parent_route_id=parent_id,
    )


def _login(client, username: str) -> str:
    token = auth.issue_token(username)
    assert client.post("/backend_login", json={"auth_token": token}).status_code == 200
    return token


def test_part_is_hidden_but_loaded_from_parent(client, conn, sample_user, sample_route):
    part_id = _add_part(conn, sample_route)

    assert [part["route_id"] for part in sql_routes.get_parts(conn, sample_route)] == [
        part_id
    ]
    assert [
        route["route_id"] for route in sql_routes.get_routes_from_author(conn, sample_user)
    ] == [sample_route]

    redirect = client.get(f"/route_{part_id}")
    assert redirect.status_code == 302
    assert redirect.headers["Location"].endswith(f"/route_{sample_route}")

    html = client.get(f"/route_{sample_route}").get_data(as_text=True)
    assert "2 parti" in html
    assert "/static/part.jpg" in html


def test_save_route_can_add_part_without_points(client, conn, sample_user, sample_route):
    token = _login(client, sample_user)
    with client.session_transaction() as sess:
        sess["pending_image_url"] = "/static/uploads/part.png"
        sess["pending_holds"] = [VALID_HOLD]
        sess["auth_token"] = token

    response = client.post(
        "/save_route",
        data={
            "saveMode": "part",
            "parentRouteId": sample_route,
            "auth_token": token,
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith(f"/route_{sample_route}")
    parts = sql_routes.get_parts(conn, sample_route)
    assert [part["image_url"] for part in parts] == ["/static/uploads/part.png"]
    assert sql_users.get_user(conn, sample_user)["points"] == 0


def test_part_cannot_be_added_to_foreign_block(client, conn, sample_route, sample_user):
    sql_users.add_user(conn, {"user_name": "Altro", "user_color": 0})
    token = _login(client, "Altro")
    with client.session_transaction() as sess:
        sess["pending_image_url"] = "/static/uploads/part.png"
        sess["pending_holds"] = [VALID_HOLD]
        sess["auth_token"] = token

    response = client.post(
        "/save_route",
        data={
            "saveMode": "part",
            "parentRouteId": sample_route,
            "auth_token": token,
        },
    )

    assert response.status_code == 403
    assert sql_routes.get_parts(conn, sample_route) == []


def test_deleting_parent_removes_parts_and_images(
    client, conn, sample_user, sample_route, monkeypatch
):
    part_id = _add_part(conn, sample_route, "/static/part.jpg")
    assert sql_holds.get_holds(conn, part_id)
    deleted: list[str] = []
    monkeypatch.setattr(
        "pages.view.image_handler.delete", lambda url: deleted.append(url)
    )

    token = _login(client, sample_user)
    response = client.post(
        f"/route_{sample_route}",
        data={"authorDelete": "1", "auth_token": token},
    )

    assert response.status_code == 302
    assert sql_routes.get_route(conn, sample_route) is None
    assert sql_routes.get_route(conn, part_id) is None
    assert sql_holds.get_holds(conn, part_id) == []
    assert sorted(deleted) == ["/static/part.jpg", "/static/test.jpg"]


def test_part_rejects_betas_and_beta_gate_ui(
    client, conn, sample_user, sample_route
):
    part_id = _add_part(conn, sample_route)
    token = _login(client, sample_user)
    headers = {"X-Auth-Token": token}

    denied = client.post(
        "/backend_add_beta",
        json={"route_id": sample_route, "title": "Beta", "body": "Testo"},
        headers=headers,
    )
    assert denied.status_code == 403

    html = client.get(f"/route_{sample_route}").get_data(as_text=True)
    assert 'id="betaForm"' not in html
    assert str(MIN_POINTS_TO_ADD_BETA) in html

    sql_users.edit_user(conn, sample_user, {"points": MIN_POINTS_TO_ADD_BETA})
    html = client.get(f"/route_{sample_route}").get_data(as_text=True)
    assert 'id="betaForm"' in html

    part_beta = client.post(
        "/backend_add_beta",
        json={"route_id": part_id, "title": "Beta", "body": "Testo"},
        headers=headers,
    )
    assert part_beta.status_code == 400
