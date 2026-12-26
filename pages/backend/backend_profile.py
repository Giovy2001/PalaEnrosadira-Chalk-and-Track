"""Endpoint JSON per profilo, statistiche, esplorazione e bete."""

from __future__ import annotations

from flask import abort, jsonify, request
from flask.typing import ResponseReturnValue

import global_values
from route_constants import (
    GRADES,
    MIN_POINTS_TO_ADD_BETA,
    POINTS_PER_ADDED_BETA,
    POINTS_PER_COMPLETED_ROUTE,
)
from scripts.database_sql import sql_betas, sql_routes, sql_users
from utils import auth


def _json_body() -> dict:
    """Restituisce il body JSON come dizionario, anche se assente o malformato."""

    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _public_user(user: dict) -> dict:
    """Rimuove dall'utente i campi sensibili prima di inviarli al client."""

    return {key: value for key, value in user.items() if key != "auth_token_hash"}


def _checked_username(data: dict) -> str:
    """Restituisce l'utente autenticato, rifiutando username contraffatti."""

    username = auth.require_user()
    requested = data.get("username")
    if requested is not None and requested != username:
        abort(403)
    return username


def _completed_routes(user: dict) -> list[dict]:
    """Traduce gli ID completati dell'utente in dati route leggibili."""

    conn = global_values.get_connection()
    completed: list[dict] = []
    for route_id in user.get("serialized_completed_routes") or []:
        route = sql_routes.get_route(conn, route_id)
        if route is not None:
            completed.append(
                {
                    "route_id": route["route_id"],
                    "route_name": route["route_name"],
                    "route_grade": route["route_grade"],
                    "image_url": route["image_url"],
                    "creation_date": route["creation_date"],
                }
            )
    return completed


def update_color() -> ResponseReturnValue:
    """Aggiorna il colore del profilo dell'utente autenticato."""

    data = _json_body()
    username = _checked_username(data)
    color_id = data.get("color_id")
    try:
        color = int(color_id)
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Colore non valido"}), 400
    if not 0 <= color <= 7:
        return jsonify({"success": False, "message": "Colore non valido"}), 400

    try:
        sql_users.edit_user(
            global_values.get_connection(), username, {"user_color": str(color)}
        )
    except Exception as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    return jsonify({"success": True, "color_id": color})


def get_profile() -> ResponseReturnValue:
    """Restituisce utente, blocchi creati e blocchi completati."""

    data = _json_body()
    username = _checked_username(data)
    conn = global_values.get_connection()
    user = sql_users.get_user(conn, username)
    if not user.get("exist"):
        return jsonify({"success": False, "message": "Utente non trovato"}), 404

    return jsonify(
        {
            "success": True,
            "user": _public_user(user),
            "routes": sql_routes.get_routes_from_author(conn, username),
            "completed": _completed_routes(user),
        }
    )


def get_completed() -> ResponseReturnValue:
    """Restituisce solo i blocchi completati dall'utente autenticato."""

    data = _json_body()
    username = _checked_username(data)
    user = sql_users.get_user(global_values.get_connection(), username)
    if not user.get("exist"):
        return jsonify({"success": False, "message": "Utente non trovato"}), 404
    return jsonify({"success": True, "completed": _completed_routes(user)})


def complete_route() -> ResponseReturnValue:
    """Segna un blocco come completato, assegnando i punti una sola volta."""

    data = _json_body()
    username = _checked_username(data)
    conn = global_values.get_connection()
    try:
        route_id = int(data.get("route_id"))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Blocco non valido"}), 400

    route = sql_routes.get_route(conn, route_id)
    if route is None or route.get("parent_route_id") is not None:
        return jsonify({"success": False, "message": "Blocco non trovato"}), 404

    user = sql_users.get_user(conn, username)
    completed = list(user.get("serialized_completed_routes") or [])
    if route_id not in completed:
        completed.append(route_id)
        sql_users.edit_completed_routes(conn, username, completed)
        sql_users.add_points(conn, username, POINTS_PER_COMPLETED_ROUTE)

    updated = sql_users.get_user(conn, username)
    return jsonify(
        {
            "success": True,
            "points": updated["points"],
            "completed": _completed_routes(updated),
        }
    )


def _search_text(data: dict, key: str, max_len: int) -> str | None:
    """Valida un filtro testuale opzionale, rifiutando tipi e valori anomali."""

    value = data.get(key)
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError("Parametri di ricerca non validi")
    value = value.strip()
    if not value or len(value) > max_len or any(ord(char) < 32 for char in value):
        raise ValueError("Parametri di ricerca non validi")
    return value


def _search_limit(data: dict) -> int:
    """Valida e limita il numero massimo di risultati richiesti."""

    if "limit" not in data or data["limit"] is None or data["limit"] == "":
        return 50
    raw = data["limit"]
    if isinstance(raw, bool) or not isinstance(raw, (int, str)):
        raise ValueError("Limite non valido")
    try:
        limit = int(raw)
    except ValueError as exc:
        raise ValueError("Limite non valido") from exc
    if not 1 <= limit <= 200:
        raise ValueError("Limite non valido")
    return limit


def search_routes() -> ResponseReturnValue:
    """Cerca blocchi per autore, nome e grado, con esclusioni opzionali."""

    data = _json_body()
    # Esplora e archivio sono pubblici in lettura: nessuna autorizzazione richiesta.
    try:
        author = _search_text(data, "author", sql_users.MAX_USERNAME_LENGTH)
        name = _search_text(data, "name", 80)
        grade = _search_text(data, "grade", 10)
        if grade is not None and grade not in GRADES:
            raise ValueError("Grado non valido")
        limit = _search_limit(data)
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400

    excluded = data.get("excluded_ids") or []
    if not isinstance(excluded, list):
        excluded = []
    routes = sql_routes.search_routes(
        global_values.get_connection(),
        author=author,
        name=name,
        grade=grade,
        excluded_ids=[int(value) for value in excluded if str(value).isdigit()],
        limit=limit,
    )
    return jsonify({"success": True, "routes": routes})


BETA_TITLE_MAX = 80
BETA_BODY_MAX = 2000


def _beta_payload(data: dict) -> dict:
    """Valida e limita titolo e testo di una beta."""

    title, body = data.get("title"), data.get("body")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Titolo beta obbligatorio")
    if not isinstance(body, str) or not body.strip():
        raise ValueError("Testo beta obbligatorio")
    title, body = title.strip(), body.strip()
    if len(title) > BETA_TITLE_MAX or len(body) > BETA_BODY_MAX:
        raise ValueError("Beta troppo lunga")
    return {"title": title, "body": body}


def _beta_ids(data: dict) -> tuple[int, int]:
    """Estrae e valida gli ID di route e beta dal body della richiesta."""

    try:
        return int(data.get("route_id")), int(data.get("beta_id"))
    except (TypeError, ValueError) as exc:
        raise ValueError("Beta non valida") from exc


def add_beta() -> ResponseReturnValue:
    """Aggiunge una beta a un blocco esistente."""

    data = _json_body()
    username = _checked_username(data)
    conn = global_values.get_connection()
    try:
        route_id = int(data.get("route_id"))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Blocco non valido"}), 400
    route = sql_routes.get_route(conn, route_id)
    if route is None:
        return jsonify({"success": False, "message": "Blocco non trovato"}), 404
    if route.get("parent_route_id") is not None:
        return jsonify({"success": False, "message": "Blocco non valido"}), 400
    if route.get("archived"):
        return (
            jsonify(
                {
                    "success": False,
                    "message": "Non è possibile aggiungere beta a un blocco archiviato",
                }
            ),
            400,
        )
    user = sql_users.get_user(conn, username)
    if not auth.is_admin(username) and int(user.get("points") or 0) < MIN_POINTS_TO_ADD_BETA:
        return (
            jsonify(
                {
                    "success": False,
                    "message": (
                        "Per aggiungere una beta servono almeno "
                        f"{MIN_POINTS_TO_ADD_BETA} punti"
                    ),
                }
            ),
            403,
        )
    try:
        sql_betas.add_beta(conn, route_id, _beta_payload(data))
        sql_users.add_points(conn, username, POINTS_PER_ADDED_BETA)
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    return jsonify({"success": True, "betas": sql_betas.get_betas(conn, route_id)})


def _managed_beta(data: dict) -> tuple[int, int] | tuple[None, None]:
    """Verifica gestore della route (autore o admin) e appartenenza della beta."""

    conn = global_values.get_connection()
    try:
        route_id, beta_id = _beta_ids(data)
    except ValueError:
        return None, None
    auth.require_author(route_id)  # 401/404/403 per chi non è autore o admin
    beta = sql_betas.get_beta(conn, beta_id)
    if beta is None or beta["route_id"] != route_id:
        return None, None
    return route_id, beta_id


def edit_beta() -> ResponseReturnValue:
    """Modifica una beta di una route gestita dall'autore o da un admin."""

    data = _json_body()
    route_id, beta_id = _managed_beta(data)
    if route_id is None:
        return jsonify({"success": False, "message": "Beta non trovata"}), 404
    try:
        payload = _beta_payload(data)
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    sql_betas.edit_beta(global_values.get_connection(), beta_id, payload)
    return jsonify(
        {
            "success": True,
            "betas": sql_betas.get_betas(global_values.get_connection(), route_id),
        }
    )


def del_beta() -> ResponseReturnValue:
    """Elimina una beta di una route gestita dall'autore o da un admin."""

    data = _json_body()
    route_id, beta_id = _managed_beta(data)
    if route_id is None:
        return jsonify({"success": False, "message": "Beta non trovata"}), 404
    conn = global_values.get_connection()
    sql_betas.del_beta(conn, beta_id)
    return jsonify({"success": True, "betas": sql_betas.get_betas(conn, route_id)})
