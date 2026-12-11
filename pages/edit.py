"""Modifica delle prese e dei dettagli di una route."""

from __future__ import annotations

import json

from flask import abort, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue

import global_values
from route_constants import GRADES
from scripts.database_sql import sql_holds, sql_routes
from utils import auth


def edit_holds(route_id: int) -> ResponseReturnValue:
    """Sostituisce le prese di una route dopo la verifica di autore o admin."""

    conn = global_values.get_connection()
    route, _ = auth.require_author(route_id)

    if request.method == "POST":
        raw_holds = request.form.get("jsonHolds")
        if not raw_holds:
            return render_template(
                "create_route.html",
                data={"image_url": route["image_url"], "holds_array": []},
                error="Nessuna presa selezionata",
            ), 400
        try:
            parsed = json.loads(raw_holds)
            if not isinstance(parsed, list) or not parsed:
                raise ValueError("Seleziona almeno una presa")
            holds = [
                hold.get("data", hold) if isinstance(hold, dict) else hold
                for hold in parsed
            ]
            sql_holds.edit_holds(conn, route_id, holds)
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return render_template(
                "create_route.html",
                data={
                    "image_url": route["image_url"],
                    "holds_array": sql_holds.get_holds(conn, route_id),
                },
                error=f"Prese non valide: {exc}",
            ), 400
        return redirect(url_for("view_route", route_id=route_id))

    return render_template(
        "create_route.html",
        data={
            "image_url": route["image_url"],
            "holds_array": sql_holds.get_holds(conn, route_id),
        },
    )


def _block_images(conn, block_id: int) -> list[dict]:
    """Restituisce la foto principale e le parti di un blocco con le prese."""

    block = sql_routes.get_route(conn, block_id)
    if block is None:
        abort(404)
    images = [
        {
            "route_id": block_id,
            "label": "Foto principale",
            "image_url": block["image_url"],
            "holds": sql_holds.get_holds(conn, block_id),
        }
    ]
    for position, part in enumerate(sql_routes.get_parts(conn, block_id), start=2):
        images.append(
            {
                "route_id": part["route_id"],
                "label": f"Parte {position}",
                "image_url": part["image_url"],
                "holds": sql_holds.get_holds(conn, part["route_id"]),
            }
        )
    return images


def select_edit_part(route_id: int) -> ResponseReturnValue:
    """Chiede quale parte del blocco modificare quando ce n'è più di una."""

    conn = global_values.get_connection()
    route, _ = auth.require_author(route_id)

    # Se si arriva da una foto aggiuntiva, si torna al blocco di appartenenza.
    parent_id = route.get("parent_route_id")
    if parent_id is not None:
        route_id = int(parent_id)
        route = sql_routes.get_route(conn, route_id)
        if route is None:
            abort(404)

    images = _block_images(conn, route_id)
    if len(images) == 1:
        return redirect(url_for("edit_holds", route_id=route_id))

    return render_template(
        "select_edit_part.html",
        route=route,
        part_options=[
            {
                "route_id": image["route_id"],
                "label": image["label"],
                "image_url": image["image_url"],
                "holds_count": len(image["holds"]),
            }
            for image in images
        ],
    )


def edit_order(route_id: int) -> ResponseReturnValue:
    """Assegna i numeri d'ordine alle prese di un intero blocco."""

    conn = global_values.get_connection()
    route, _ = auth.require_author(route_id)
    block_id = int(route.get("parent_route_id") or route_id)
    block = sql_routes.get_route(conn, block_id)
    if block is None:
        abort(404)

    route_ids = [
        block_id,
        *[part["route_id"] for part in sql_routes.get_parts(conn, block_id)],
    ]

    if request.method == "POST":
        raw_order = request.form.get("jsonOrder")
        try:
            if raw_order is None:
                raise ValueError("Ordine delle prese mancante")
            parsed = json.loads(raw_order)
            if not isinstance(parsed, list):
                raise ValueError("Ordine delle prese non valido")
            sql_holds.set_order_numbers(conn, route_ids, parsed)
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return render_template(
                "edit_order.html",
                route=block,
                order_images=_block_images(conn, block_id),
                error=f"Ordine non valido: {exc}",
            ), 400
        return redirect(url_for("view_route", route_id=block_id))

    return render_template(
        "edit_order.html",
        route=block,
        order_images=_block_images(conn, block_id),
    )


def edit_name_description(route_id: int) -> ResponseReturnValue:
    """Modifica nome, grado e descrizione della route indicata (autore o admin)."""

    conn = global_values.get_connection()
    route, _ = auth.require_author(route_id)

    if request.method == "POST":
        name = (request.form.get("routeName") or "").strip()
        grade = request.form.get("routeGrade") or None
        description = request.form.get("routeDescription") or ""
        if not name:
            return render_template(
                "save_route.html",
                route_object=route,
                author=route["author"],
                error="Nome obbligatorio",
                grades=GRADES,
            ), 400
        if grade and grade not in GRADES:
            return render_template(
                "save_route.html",
                route_object=route,
                author=route["author"],
                error="Grado non valido",
                grades=GRADES,
            ), 400
        sql_routes.edit_route(
            conn,
            route_id,
            {
                "route_name": name,
                "route_grade": grade,
                "route_description": description,
            },
        )
        return redirect(url_for("view_route", route_id=route_id))

    return render_template(
        "save_route.html", route_object=route, author=route["author"], grades=GRADES
    )
