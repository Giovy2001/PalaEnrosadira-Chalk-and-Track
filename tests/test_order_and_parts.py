"""Test di DX/SX, scelta della parte e ordine delle prese."""

from __future__ import annotations

import json
import re

import pytest

from scripts.database_sql import sql_holds, sql_routes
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


def test_dx_and_sx_are_accepted_constraints(conn, sample_route):
    sql_holds.edit_holds(
        conn,
        sample_route,
        [
            {**VALID_HOLD, "x": 0.2, "constraint_id": "right"},
            {**VALID_HOLD, "x": 0.8, "constraint_id": "left"},
        ],
    )

    assert [hold["constraint_id"] for hold in sql_holds.get_holds(conn, sample_route)] == [
        "right",
        "left",
    ]


def test_dx_sx_options_and_legend_are_visible(client, sample_user, sample_route):
    token = _login(client, sample_user)

    editor = client.get(
        f"/edit_holds_{sample_route}", headers={"X-Auth-Token": token}
    ).get_data(as_text=True)
    assert 'value="right"' in editor
    assert 'value="left"' in editor
    assert "Destra (DX)" in editor
    assert "Sinistra (SX)" in editor

    view = client.get(f"/route_{sample_route}").get_data(as_text=True)
    assert ">DX<" in view
    assert ">SX<" in view
    assert "Destra" in view
    assert "Sinistra" in view


def test_creating_a_block_ignores_order_numbers(conn, sample_user):
    route_id = sql_routes.add_route(
        conn,
        {
            "route_name": "Via nuova",
            "author": sample_user,
            "image_url": "/static/new.jpg",
        },
        [{**VALID_HOLD, "order_numbers": [1, 2]}],
    )

    assert sql_holds.get_holds(conn, route_id)[0]["order_numbers"] == []


def test_order_numbers_are_block_wide_and_support_repeated_holds(
    conn, sample_route
):
    part_id = _add_part(conn, sample_route)
    main_hold = sql_holds.get_holds(conn, sample_route)[0]
    part_hold = sql_holds.get_holds(conn, part_id)[0]
    route_ids = [sample_route, part_id]

    sql_holds.set_order_numbers(
        conn,
        route_ids,
        [
            {"hold_id": main_hold["hold_id"], "order_numbers": [1, 3]},
            {"hold_id": part_hold["hold_id"], "order_numbers": [2]},
        ],
    )

    assert sql_holds.get_holds(conn, sample_route)[0]["order_numbers"] == [1, 3]
    assert sql_holds.get_holds(conn, part_id)[0]["order_numbers"] == [2]

    with pytest.raises(ValueError):
        sql_holds.set_order_numbers(
            conn,
            route_ids,
            [
                {"hold_id": main_hold["hold_id"], "order_numbers": [1]},
                {"hold_id": part_hold["hold_id"], "order_numbers": [1]},
            ],
        )


def test_order_rejects_holds_from_outside_the_block(conn, sample_route, sample_user):
    other_route = sql_routes.add_route(
        conn,
        {
            "route_name": "Altra via",
            "author": sample_user,
            "image_url": "/static/other.jpg",
        },
        [VALID_HOLD],
    )
    other_hold = sql_holds.get_holds(conn, other_route)[0]

    with pytest.raises(ValueError):
        sql_holds.set_order_numbers(
            conn,
            [sample_route],
            [{"hold_id": other_hold["hold_id"], "order_numbers": [1]}],
        )


def test_edit_order_page_saves_numbers_for_the_whole_block(
    client, conn, sample_user, sample_route
):
    part_id = _add_part(conn, sample_route)
    token = _login(client, sample_user)
    headers = {"X-Auth-Token": token}

    page = client.get(f"/edit_order_{sample_route}", headers=headers)
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Ordine delle prese" in html
    assert "Foto principale" in html
    assert "Parte 2" in html
    assert "/static/part.jpg" in html
    assert 'id="orderPartSelect"' in html

    main_hold = sql_holds.get_holds(conn, sample_route)[0]
    part_hold = sql_holds.get_holds(conn, part_id)[0]
    assignments = [
        {"hold_id": main_hold["hold_id"], "order_numbers": [1]},
        {"hold_id": part_hold["hold_id"], "order_numbers": [2]},
    ]
    response = client.post(
        f"/edit_order_{sample_route}",
        data={"jsonOrder": json.dumps(assignments), "auth_token": token},
    )
    assert response.status_code == 302
    assert sql_holds.get_holds(conn, sample_route)[0]["order_numbers"] == [1]
    assert sql_holds.get_holds(conn, part_id)[0]["order_numbers"] == [2]

    view_html = client.get(f"/route_{sample_route}").get_data(as_text=True)
    assert 'id="viewerOrder"' in view_html
    assert "Modifica ordine prese" in view_html
    assert re.search(r'"order_numbers":\s*\[1\]', view_html)
    assert re.search(r'"order_numbers":\s*\[2\]', view_html)


def test_editing_holds_preserves_order_numbers(client, conn, sample_user, sample_route):
    hold = sql_holds.get_holds(conn, sample_route)[0]
    sql_holds.set_order_numbers(
        conn,
        [sample_route],
        [{"hold_id": hold["hold_id"], "order_numbers": [2]}],
    )
    hold = sql_holds.get_holds(conn, sample_route)[0]
    token = _login(client, sample_user)

    response = client.post(
        f"/edit_holds_{sample_route}",
        data={
            "jsonHolds": json.dumps([{"data": hold}]),
            "auth_token": token,
        },
    )
    assert response.status_code == 302
    assert sql_holds.get_holds(conn, sample_route)[0]["order_numbers"] == [2]


def test_author_holds_asks_which_part_to_edit(client, conn, sample_user, sample_route):
    token = _login(client, sample_user)

    direct = client.post(
        f"/route_{sample_route}",
        data={"authorHolds": "1", "auth_token": token},
    )
    assert direct.status_code == 302
    assert direct.headers["Location"].endswith(f"/edit_holds_{sample_route}")

    _add_part(conn, sample_route)
    choose = client.post(
        f"/route_{sample_route}",
        data={"authorHolds": "1", "auth_token": token},
    )
    assert choose.status_code == 302
    assert choose.headers["Location"].endswith(
        f"/select_edit_part_{sample_route}"
    )

    page = client.get(choose.headers["Location"]).get_data(as_text=True)
    assert "Quale parte vuoi modificare?" in page
    assert "Foto principale" in page
    assert "Parte 2" in page
    assert "/static/part.jpg" in page


def test_view_and_explore_show_parts_and_order_chips(
    client, conn, sample_user, sample_route
):
    part_id = _add_part(conn, sample_route)
    route = sql_routes.get_route(conn, sample_route)

    view_html = client.get(f"/route_{sample_route}").get_data(as_text=True)
    assert "2 parti" in view_html

    main_hold = sql_holds.get_holds(conn, sample_route)[0]
    part_hold = sql_holds.get_holds(conn, part_id)[0]
    sql_holds.set_order_numbers(
        conn,
        [sample_route, part_id],
        [
            {"hold_id": main_hold["hold_id"], "order_numbers": [1]},
            {"hold_id": part_hold["hold_id"], "order_numbers": [2]},
        ],
    )

    view_html = client.get(f"/route_{sample_route}").get_data(as_text=True)
    assert "route-hero__order" in view_html
    assert ">Ordine<" in view_html

    explore_html = client.get("/").get_data(as_text=True)
    assert route["creation_date"] in explore_html
    assert ">Blocco<" not in explore_html
    assert "2 parti" in explore_html
    assert ">Ordine<" in explore_html
    assert '"image_count"' in explore_html
    assert '"has_order"' in explore_html


def test_create_user_page_explains_rules_and_links_terms(client):
    html = client.get("/create_user").get_data(as_text=True)

    assert 'name="username-input"' in html
    assert "Il nome utente non è modificabile" in html
    assert "admin" in html
    assert "giovy" in html
    assert "Leggi le condizioni di utilizzo" in html
    assert "origin=create_user" in html


def test_terms_page_can_return_to_profile_creation(client):
    html = client.get("/use_condition?origin=create_user").get_data(as_text=True)

    assert "Torna alla creazione profilo" in html
    assert 'href="/create_user"' in html
