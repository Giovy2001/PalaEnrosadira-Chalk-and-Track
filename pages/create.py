"""Creazione di una route in tre passaggi."""

from __future__ import annotations

import json
import logging

from flask import redirect, render_template, request, session, url_for
from flask.typing import ResponseReturnValue

import global_values
import settings
from route_constants import GRADES, POINTS_PER_CREATED_ROUTE
from scripts import image_handler
from scripts.database_sql import sql_holds, sql_pending, sql_routes, sql_users
from utils import auth

logger = logging.getLogger(__name__)


def _select_image_page(
    error: str | None = None, status: int = 200
) -> ResponseReturnValue:
    """Renderizza la fase foto con le bozze dell'utente corrente."""

    username = auth.current_username()
    drafts = (
        sql_pending.get_for_author(global_values.get_connection(), username)
        if username
        else []
    )
    return render_template("select_image.html", drafts=drafts, error=error), status


def select_image() -> ResponseReturnValue:
    """Primo passaggio: carica e valida la foto della via."""

    if request.method == "POST":
        username = auth.require_user()
        upload = request.files.get("image")
        if upload is None or not upload.filename:
            return _select_image_page("Seleziona un'immagine prima di continuare", 400)
        if (upload.mimetype or "").lower() not in settings.ALLOWED_UPLOAD_FORMATS:
            return _select_image_page(
                "Formato immagine non supportato: usa JPEG, PNG, WebP, GIF o AVIF", 400
            )
        try:
            image_url = image_handler.put(upload.filename, upload.read())
        except (ValueError, RuntimeError) as exc:
            return _select_image_page(str(exc), 400)

        conn = global_values.get_connection()
        try:
            draft = sql_pending.add(conn, username, image_url)
        except (ValueError, RuntimeError) as exc:
            image_handler.delete(image_url)
            return _select_image_page(str(exc), 400)

        session["pending_image_url"] = image_url
        session["pending_draft_id"] = draft["draft_id"]
        session.pop("pending_holds", None)
        return redirect(url_for("create_route"))

    return _select_image_page()


def resume_image(draft_id: int) -> ResponseReturnValue:
    """Riprende una bozza di immagine portando al posizionamento prese."""

    draft, _ = auth.require_draft_author(draft_id)
    session["pending_image_url"] = draft["image_url"]
    session["pending_draft_id"] = draft["draft_id"]
    session.pop("pending_holds", None)
    sql_pending.touch(global_values.get_connection(), draft_id)
    return redirect(url_for("create_route"))


def discard_image(draft_id: int) -> ResponseReturnValue:
    """Scarta una bozza: rimuove il record e poi l'immagine salvata."""

    draft, _ = auth.require_draft_author(draft_id)
    conn = global_values.get_connection()
    if sql_routes.has_image_url(conn, draft["image_url"]):
        return _select_image_page(
            "Questa foto è già associata a una via: non può essere scartata.", 400
        )

    sql_pending.delete(conn, draft_id)
    try:
        image_handler.delete(draft["image_url"])
    except (ValueError, RuntimeError):
        # Il cron rimuoverà eventuali residui: la bozza è già stata tolta dal DB.
        logger.warning("Impossibile eliminare l'immagine della bozza %s", draft_id, exc_info=True)

    if session.get("pending_draft_id") == draft_id:
        session.pop("pending_image_url", None)
        session.pop("pending_draft_id", None)
        session.pop("pending_holds", None)
    return redirect(url_for("select_image"))


def create_route() -> ResponseReturnValue:
    """Secondo passaggio: acquisisce e valida le prese selezionate."""

    image_url = session.get("pending_image_url")
    if not image_url:
        return redirect(url_for("select_image"))

    if request.method == "POST":
        auth.require_user()
        raw_holds = request.form.get("jsonHolds")
        if not raw_holds:
            return render_template(
                "create_route.html",
                data={"image_url": image_url, "holds_array": []},
                error="Nessuna presa selezionata",
            ), 400
        try:
            holds = json.loads(raw_holds)
            if not isinstance(holds, list) or not holds:
                raise ValueError("Seleziona almeno una presa")
            validated = sql_holds.validate_holds(
                [hold.get("data", hold) if isinstance(hold, dict) else hold for hold in holds]
            )
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return render_template(
                "create_route.html",
                data={"image_url": image_url, "holds_array": []},
                error=f"Prese non valide: {exc}",
            ), 400

        draft_id = session.get("pending_draft_id")
        if draft_id:
            sql_pending.touch(global_values.get_connection(), draft_id)
        session["pending_holds"] = validated
        return redirect(url_for("save_route"))

    return render_template(
        "create_route.html", data={"image_url": image_url, "holds_array": []}
    )


def _is_admin(username: str | None) -> bool:
    """Indica se l'utente corrente può pubblicare per conto di altri."""

    return bool(username and username in settings.ADMIN_USERS)


def _author_choices(viewer: str | None) -> list[str]:
    """Restituisce gli utenti selezionabili come autore (solo per gli admin)."""

    if not _is_admin(viewer):
        return []
    users = sql_users.get_all_users(global_values.get_connection())
    names = {user["user_name"] for user in users if user.get("user_name")}
    return sorted(names, key=str.casefold)


def _parent_choices(viewer: str | None) -> list[dict]:
    """Restituisce i blocchi a cui l'utente può aggiungere una foto."""

    if not viewer:
        return []
    conn = global_values.get_connection()
    if _is_admin(viewer):
        return sql_routes.search_routes(conn, archived=False)
    return sql_routes.search_routes(conn, author=viewer, archived=False)


def _resolve_author(
    viewer: str, requested_author: str | None
) -> tuple[str | None, str | None]:
    """Sceglie l'autore della via: l'admin può indicare un altro utente."""

    requested = (requested_author or "").strip()
    if not _is_admin(viewer) or not requested:
        return viewer, None

    user = sql_users.get_user(global_values.get_connection(), requested)
    if not user.get("exist"):
        return None, "Utente selezionato non valido"
    return user["user_name"], None


def _render_save_route(
    viewer: str | None,
    selected_author: str | None,
    error: str | None = None,
    status: int = 200,
) -> ResponseReturnValue:
    """Renderizza la finalizzazione con la lista autori corretta per il ruolo."""

    return render_template(
        "save_route.html",
        route_object=None,
        error=error,
        author=selected_author or viewer,
        authors=_author_choices(viewer),
        parent_choices=_parent_choices(viewer),
        grades=GRADES,
    ), status


def _clear_pending_route() -> None:
    """Rimuove dalla sessione i dati temporanei della creazione."""

    session.pop("pending_image_url", None)
    session.pop("pending_draft_id", None)
    session.pop("pending_holds", None)


def _save_route_part(
    viewer: str, image_url: str | None, holds: object
) -> ResponseReturnValue:
    """Aggiunge la foto corrente come parte di un blocco esistente."""

    if not image_url or not isinstance(holds, list) or not holds:
        return _render_save_route(
            viewer,
            viewer,
            "Sessione di creazione scaduta: ricarica la foto e le prese",
            400,
        )

    raw_parent = (request.form.get("parentRouteId") or "").strip()
    try:
        parent_id = int(raw_parent)
    except (TypeError, ValueError):
        return _render_save_route(
            viewer, viewer, "Seleziona il blocco a cui aggiungere la foto", 400
        )

    conn = global_values.get_connection()
    parent = sql_routes.get_route(conn, parent_id)
    if parent is None or parent.get("parent_route_id") is not None:
        return _render_save_route(
            viewer, viewer, "Il blocco selezionato non è valido", 400
        )
    if parent["author"] != viewer and not _is_admin(viewer):
        return _render_save_route(
            viewer, viewer, "Non puoi aggiungere foto a questo blocco", 403
        )
    if parent.get("archived"):
        return _render_save_route(
            viewer,
            viewer,
            "Non puoi aggiungere foto a un blocco archiviato",
            400,
        )

    try:
        sql_routes.add_route(
            conn,
            {
                "route_name": parent["route_name"],
                "author": parent["author"],
                "route_grade": parent["route_grade"],
                "route_description": parent["route_description"],
                "image_url": image_url,
            },
            holds,
            parent_route_id=parent_id,
        )
        draft_id = session.get("pending_draft_id")
        if draft_id:
            sql_pending.delete(conn, draft_id)
    except ValueError as exc:
        return _render_save_route(viewer, viewer, str(exc), 400)

    _clear_pending_route()
    return redirect(url_for("view_route", route_id=parent_id))


def save_route() -> ResponseReturnValue:
    """Terzo passaggio: salva la route con nome, grado e descrizione."""

    image_url = session.get("pending_image_url")
    holds = session.get("pending_holds")
    username = auth.current_username()

    if request.method == "POST":
        viewer = auth.require_user()
        if (request.form.get("saveMode") or "new") == "part":
            return _save_route_part(viewer, image_url, holds)

        author, author_error = _resolve_author(viewer, request.form.get("author"))
        if author_error:
            return _render_save_route(viewer, viewer, author_error, 400)

        route_name = (request.form.get("routeName") or "").strip()
        grade = request.form.get("routeGrade") or None
        description = request.form.get("routeDescription") or ""

        if not route_name:
            return _render_save_route(
                viewer, author, "Il nome della via è obbligatorio", 400
            )
        if grade and grade not in GRADES:
            return _render_save_route(viewer, author, "Grado non valido", 400)
        if not image_url or not isinstance(holds, list) or not holds:
            return _render_save_route(
                viewer,
                author,
                "Sessione di creazione scaduta: ricarica la foto e le prese",
                400,
            )

        try:
            conn = global_values.get_connection()
            sql_routes.add_route(
                conn,
                {
                    "route_name": route_name,
                    "author": author,
                    "route_grade": grade,
                    "route_description": description,
                    "image_url": image_url,
                },
                holds,
            )
            # Punti attribuiti all'autore a cui viene intestata la via.
            sql_users.add_points(conn, author, POINTS_PER_CREATED_ROUTE)
            draft_id = session.get("pending_draft_id")
            if draft_id:
                sql_pending.delete(conn, draft_id)
        except ValueError as exc:
            return _render_save_route(viewer, author, str(exc), 400)

        _clear_pending_route()
        return redirect(url_for("render_home_archive"))

    return _render_save_route(username, username)
