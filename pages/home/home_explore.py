"""Feed Esplora: blocchi non completati in modalità schermo intero."""

from __future__ import annotations

from flask import render_template
from flask.typing import ResponseReturnValue
import libsql

import global_values
from scripts.database_sql import sql_holds, sql_routes, sql_users
from utils import auth


def completed_route_ids(conn: libsql.Connection, username: str | None) -> list[int]:
    """Restituisce gli ID dei blocchi già completati dall'utente."""

    if not username:
        return []
    user = sql_users.get_user(conn, username)
    if not user.get("exist"):
        return []
    return [
        int(route_id)
        for route_id in user.get("serialized_completed_routes") or []
        if str(route_id).isdigit()
    ]


def render_home_explore() -> ResponseReturnValue:
    """Mostra il feed dei blocchi non completati a schermo intero."""

    conn = global_values.get_connection()
    completed_ids = set(completed_route_ids(conn, auth.current_username()))
    routes = sql_routes.search_routes(
        conn,
        archived=False,
    )

    route_ids = [int(route["route_id"]) for route in routes]
    parts_counts = sql_routes.get_parts_counts(conn, route_ids)
    ordered_blocks = sql_holds.block_ids_with_order(conn, route_ids)
    for route in routes:
        route_id = int(route["route_id"])
        route["image_count"] = 1 + parts_counts.get(route_id, 0)
        route["has_order"] = route_id in ordered_blocks
        route["completed"] = route_id in completed_ids

    return render_template("home/explore.html", routes=routes, empty=not routes)
