"""Feed Esplora: blocchi recenti, escludendo quelli già completati."""

from __future__ import annotations

import random
from typing import Any

from flask import render_template, request
from flask.typing import ResponseReturnValue

import global_values
from scripts.database_sql import sql_routes, sql_users
from utils import auth

HEAD_SIZE = 6


def select_feed_routes(
    routes: list[dict], *, rng: Any = random, head_size: int = HEAD_SIZE
) -> list[dict]:
    """Mantiene i più recenti in testa e mescola il resto del feed."""

    if len(routes) <= head_size:
        return list(routes)
    head, tail = routes[:head_size], routes[head_size:]
    rng.shuffle(tail)
    return head + tail


def render_home_explore() -> ResponseReturnValue:
    """Mostra il feed dei blocchi recenti non ancora completati."""

    conn = global_values.get_connection()
    username = auth.current_username()

    completed_ids: list[int] = []
    if username:
        user = sql_users.get_user(conn, username)
        if user.get("exist"):
            completed_ids = [
                int(route_id)
                for route_id in user.get("serialized_completed_routes") or []
                if str(route_id).isdigit()
            ]

    routes = select_feed_routes(
        sql_routes.search_routes(conn, excluded_ids=completed_ids, limit=50)
    )
    fullscreen = request.args.get("fullscreen") in {"1", "true", "on"}
    return render_template(
        "home/explore.html", routes=routes, empty=not routes, fullscreen=fullscreen
    )
