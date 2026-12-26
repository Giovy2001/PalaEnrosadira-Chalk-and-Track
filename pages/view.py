"""Visualizzazione e azioni sulla singola route."""

from __future__ import annotations

import logging

from flask import abort, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue

import global_values
from route_constants import MIN_POINTS_TO_ADD_BETA, POINTS_PER_COMPLETED_ROUTE
from scripts import image_handler
from scripts.database_sql import sql_betas, sql_holds, sql_routes, sql_users
from utils import auth

logger = logging.getLogger(__name__)


def _load_route(route_id: int) -> dict:
    """Carica la route o interrompe la richiesta con un 404."""

    route = sql_routes.get_route(global_values.get_connection(), route_id)
    if route is None:
        abort(404)
    return route


def _parts_with_holds(conn, route_id: int) -> list[dict]:
    """Restituisce le foto aggiuntive del blocco con le rispettive prese."""

    return [
        {**part, "holds": sql_holds.get_holds(conn, part["route_id"])}
        for part in sql_routes.get_parts(conn, route_id)
    ]


def view_route(route_id: int) -> ResponseReturnValue:
    """Mostra la route e gestisce completamento, modifica ed eliminazione."""

    conn = global_values.get_connection()
    route = _load_route(route_id)
    username = auth.current_username()

    # Una foto aggiuntiva non è un blocco autonomo: si apre dal blocco padre.
    if route.get("parent_route_id") is not None:
        return redirect(url_for("view_route", route_id=route["parent_route_id"]))

    if request.method == "POST":
        if "completeRoute" in request.form or "uncompleteRoute" in request.form:
            user = auth.require_user()
            if route["archived"]:
                abort(400)
            user_data = sql_users.get_user(conn, user)
            completed = list(user_data.get("serialized_completed_routes") or [])

            if "completeRoute" in request.form:
                if route_id not in completed:
                    completed.append(route_id)
                    sql_users.edit_completed_routes(conn, user, completed)
                    sql_users.add_points(conn, user, POINTS_PER_COMPLETED_ROUTE)
            elif route_id in completed:
                completed.remove(route_id)
                sql_users.edit_completed_routes(conn, user, completed)
                # I punti della chiusura vengono restituiti, senza scendere sotto zero.
                remaining_points = max(
                    0, int(user_data.get("points") or 0) - POINTS_PER_COMPLETED_ROUTE
                )
                sql_users.edit_user(conn, user, {"points": remaining_points})
            return redirect(url_for("view_route", route_id=route_id))

        route, username = auth.require_author(route_id)

        if "authorName" in request.form:
            return redirect(url_for("edit_name_description", route_id=route_id))
        if "authorHolds" in request.form:
            if sql_routes.get_parts(conn, route_id):
                return redirect(
                    url_for("select_edit_part", route_id=route_id)
                )
            return redirect(url_for("edit_holds", route_id=route_id))
        if "authorOrder" in request.form:
            return redirect(url_for("edit_order", route_id=route_id))
        if "authorArchive" in request.form:
            # Il pulsante inverte lo stato: permette anche di ripristinare una
            # via archiviata per errore senza perdere i suoi dati.
            archived = int(not route["archived"])
            sql_routes.edit_route(conn, route_id, {"archived": archived})
            return redirect(url_for("view_route", route_id=route_id))
        if "authorDelete" in request.form:
            image_urls = [route["image_url"]]
            image_urls.extend(
                part["image_url"] for part in sql_routes.get_parts(conn, route_id)
            )
            sql_routes.del_route(conn, route_id)  # transazione DB prima
            for image_url in dict.fromkeys(image_urls):
                try:
                    image_handler.delete(image_url)
                except Exception:
                    logger.exception("Impossibile eliminare l'immagine %s", image_url)
            return redirect(url_for("render_home_archive"))
        abort(400)

    is_author = bool(username and username == route["author"])
    holds = sql_holds.get_holds(conn, route_id)
    parts = _parts_with_holds(conn, route_id)
    has_order = any(hold["order_numbers"] for hold in holds) or any(
        hold["order_numbers"] for part in parts for hold in part["holds"]
    )
    user_points = 0
    route_completed = False
    if username:
        user_data = sql_users.get_user(conn, username)
        user_points = int(user_data.get("points") or 0)
        route_completed = route_id in (
            user_data.get("serialized_completed_routes") or []
        )
    return render_template(
        "view.html",
        route=route,
        holds=holds,
        route_parts=parts,
        image_count=1 + len(parts),
        has_order=has_order,
        viewer_images=[
            {"image_url": route["image_url"], "holds": holds},
            *[
                {"image_url": part["image_url"], "holds": part["holds"]}
                for part in parts
            ],
        ],
        betas=sql_betas.get_betas(conn, route_id),
        is_author=is_author,
        can_manage=is_author or auth.is_admin(username),
        can_add_beta=bool(
            username
            and not route["archived"]
            and (
                auth.is_admin(username)
                or user_points >= MIN_POINTS_TO_ADD_BETA
            )
        ),
        user_points=user_points,
        route_completed=route_completed,
        beta_min_points=MIN_POINTS_TO_ADD_BETA,
        current_user=username,
    )
