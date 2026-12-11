"""Test del CRUD SQL: utenti, route, prese, bete, punti e validazione."""

from __future__ import annotations

import math
import re

import pytest

from scripts.database_sql import sql_betas, sql_holds, sql_routes, sql_users

ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VALID_HOLD = {
    "x": 0.5,
    "y": 0.5,
    "size": 2,
    "progression_id": "start",
    "constraint_id": "normal",
}


def test_user_crud_roundtrip(conn):
    sql_users.add_user(conn, {"user_name": "CrudUser", "user_color": 2})
    user = sql_users.get_user(conn, "CrudUser")
    assert user["exist"] is True
    assert user["points"] == 0
    assert user["serialized_completed_routes"] == []
    assert ISO_DATE.match(user["creation_date"])
    assert ISO_DATE.match(user["last_seen_date"])

    sql_users.edit_user(conn, "CrudUser", {"user_color": "5", "points": 12})
    updated = sql_users.get_user(conn, "CrudUser")
    assert updated["user_color"] == "5"
    assert updated["points"] == 12
    assert len(sql_users.get_all_users(conn)) == 1

    sql_users.del_user(conn, "CrudUser")
    assert sql_users.get_user(conn, "CrudUser") == {"exist": False}


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"user_name": "   "},
        {"user_name": "A" * 41},
        {"user_name": "A\nB"},
        {"user_name": "Ok", "user_color": 8},
        {"user_name": "Ok", "user_color": "abc"},
    ],
)
def test_add_user_rejects_invalid_payload(conn, payload):
    with pytest.raises(ValueError):
        sql_users.add_user(conn, payload)
    assert sql_users.get_all_users(conn) == []


def test_duplicate_username_rejected_by_sql(conn, sample_user):
    with pytest.raises(ValueError, match="già esistente"):
        sql_users.add_user(conn, {"user_name": sample_user})


def test_route_crud_roundtrip(conn, sample_user):
    route_id = sql_routes.add_route(
        conn,
        {
            "route_name": "Via CRUD",
            "author": sample_user,
            "route_grade": "6A",
            "route_description": "Descrizione",
            "image_url": "/static/test.jpg",
        },
        [VALID_HOLD, {**VALID_HOLD, "progression_id": "top"}],
    )
    route = sql_routes.get_route(conn, route_id)
    assert route["route_name"] == "Via CRUD"
    assert route["route_grade"] == "6A"
    assert [item["route_id"] for item in sql_routes.get_all_routes(conn)] == [route_id]

    holds = sql_holds.get_holds(conn, route_id)
    assert len(holds) == 2
    assert all(isinstance(item["hold_id"], int) for item in holds)
    assert {item["progression_id"] for item in holds} == {"start", "top"}

    sql_routes.edit_route(
        conn,
        route_id,
        {
            "route_name": "Nuovo nome",
            "route_grade": "7A",
            "route_description": "Aggiornata",
        },
    )
    updated = sql_routes.get_route(conn, route_id)
    assert updated["route_name"] == "Nuovo nome"
    assert updated["route_grade"] == "7A"
    assert updated["route_description"] == "Aggiornata"

    sql_holds.add_holds(conn, route_id, [{**VALID_HOLD, "constraint_id": "foot"}])
    assert len(sql_holds.get_holds(conn, route_id)) == 3
    sql_holds.del_holds(conn, route_id)
    assert sql_holds.get_holds(conn, route_id) == []

    sql_routes.del_route(conn, route_id)
    assert sql_routes.get_route(conn, route_id) is None


@pytest.mark.parametrize("data", [{}, {"route_id": 999}, {"unknown": "x"}])
def test_edit_route_rejects_empty_or_disallowed_fields(conn, sample_route, data):
    before = sql_routes.get_route(conn, sample_route)
    with pytest.raises(ValueError):
        sql_routes.edit_route(conn, sample_route, data)
    assert sql_routes.get_route(conn, sample_route) == before


@pytest.mark.parametrize(
    "route_data",
    [
        {"author": "Autore", "image_url": "/static/test.jpg"},
        {"route_name": "Via", "image_url": "/static/test.jpg"},
        {"route_name": "Via", "author": "Autore"},
    ],
)
def test_add_route_requires_name_author_and_image(conn, route_data):
    with pytest.raises(ValueError):
        sql_routes.add_route(conn, route_data, [VALID_HOLD])
    assert sql_routes.get_all_routes(conn) == []


@pytest.mark.parametrize(
    "holds",
    [
        "non una lista",
        [{**VALID_HOLD, "x": 1.5}],
        [{"x": math.nan, "y": 0.5, "size": 2}],
        [{**VALID_HOLD, "size": 20}],
        [{**VALID_HOLD, "progression_id": "sconosciuto"}],
        [{**VALID_HOLD, "constraint_id": "sconosciuto"}],
    ],
)
def test_validate_holds_rejects_bad_data(holds):
    with pytest.raises(ValueError):
        sql_holds.validate_holds(holds)


def test_validate_holds_normalizes_numeric_strings():
    validated = sql_holds.validate_holds(
        [{"x": "0.5", "y": "0.25", "size": "2", "progression_id": "zone"}]
    )
    assert validated == [
        {
            "x": 0.5,
            "y": 0.25,
            "size": 2.0,
            "progression_id": "zone",
            "constraint_id": "normal",
            "order_numbers": [],
        }
    ]


def test_beta_crud_roundtrip(conn, sample_route):
    beta_id = sql_betas.add_beta(
        conn, sample_route, {"title": "  Sequenza  ", "body": "Prova"}
    )
    assert sql_betas.get_beta(conn, beta_id) == {
        "beta_id": beta_id,
        "route_id": sample_route,
        "title": "Sequenza",
        "body": "Prova",
    }
    assert len(sql_betas.get_betas(conn, sample_route)) == 1

    sql_betas.edit_beta(conn, beta_id, {"title": "Modificata"})
    assert sql_betas.get_beta(conn, beta_id)["title"] == "Modificata"
    with pytest.raises(ValueError):
        sql_betas.edit_beta(conn, beta_id, {"route_id": sample_route})
    assert sql_betas.get_beta(conn, beta_id)["title"] == "Modificata"

    sql_betas.del_beta(conn, beta_id)
    assert sql_betas.get_beta(conn, beta_id) is None

    sql_betas.add_beta(conn, sample_route, {"title": "Ultima", "body": "Testo"})
    sql_betas.del_betas(conn, sample_route)
    assert sql_betas.get_betas(conn, sample_route) == []


@pytest.mark.parametrize(
    "beta_data",
    [{"title": "", "body": "x"}, {"title": "x", "body": 5}, {"body": "x"}],
)
def test_add_beta_rejects_invalid_payload(conn, sample_route, beta_data):
    with pytest.raises(ValueError):
        sql_betas.add_beta(conn, sample_route, beta_data)
    assert sql_betas.get_betas(conn, sample_route) == []


def test_completed_routes_and_points_are_persisted(conn, sample_user, sample_route):
    sql_users.edit_completed_routes(conn, sample_user, [sample_route])
    sql_users.add_points(conn, sample_user, 5)
    user = sql_users.get_user(conn, sample_user)
    assert user["serialized_completed_routes"] == [sample_route]
    assert user["points"] == 5
    assert ISO_DATE.match(user["last_seen_date"])

    with pytest.raises(ValueError):
        sql_users.edit_completed_routes(conn, sample_user, "non una lista")
    with pytest.raises(ValueError):
        sql_users.add_points(conn, sample_user, "5")
    assert sql_users.get_user(conn, sample_user)["points"] == 5
