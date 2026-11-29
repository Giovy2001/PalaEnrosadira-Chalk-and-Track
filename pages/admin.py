"""Area admin: recupero profilo e gestione degli utenti."""

from __future__ import annotations

from flask import abort, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue

import global_values
import settings
from scripts.database_sql import sql_access, sql_admin, sql_users
from utils import auth


def _require_admin() -> str:
    """Restituisce l'admin corrente oppure risponde 403."""

    username = auth.require_user()
    if username not in settings.ADMIN_USERS:
        abort(403)
    return username


def claims() -> ResponseReturnValue:
    """Elenca le richieste di recupero."""

    _require_admin()
    requests_data = sql_access.list_requests(global_values.get_connection())
    return render_template(
        "admin/claims.html",
        requests=requests_data,
        rejected=request.args.get("rejected"),
    )


def claim_detail(request_id: int) -> ResponseReturnValue:
    """Mostra una richiesta e consente di approvarla o rifiutarla."""

    admin = _require_admin()
    conn = global_values.get_connection()
    request_data = sql_access.get_request(conn, request_id)
    if request_data is None:
        abort(404)

    if request.method == "POST":
        decision = request.form.get("decision") or ""
        try:
            code = sql_access.decide_request(
                conn, request_id, decision, admin, settings.CLAIM_CODE_TTL
            )
        except ValueError as exc:
            return render_template(
                "admin/claim.html", request_data=request_data, error=str(exc)
            ), 400
        if decision == "reject":
            return redirect(url_for("admin_claims", rejected=request_id))
        return render_template(
            "admin/claim_decision.html", request_data=request_data, code=code
        )

    return render_template("admin/claim.html", request_data=request_data)


def _render_users(
    names: list[str],
    *,
    error: str | None = None,
    source: str = "",
    target: str = "",
    merged: str | None = None,
    into: str | None = None,
) -> ResponseReturnValue:
    """Renderizza la pagina di unione account con lo stato corrente."""

    return render_template(
        "admin/users.html",
        users=names,
        error=error,
        source=source,
        target=target,
        merged=merged,
        into=into,
    )


def user_management() -> ResponseReturnValue:
    """Unisce due account: elimina il sorgente e gli trasferisce i dati."""

    admin = _require_admin()
    conn = global_values.get_connection()
    names = sorted(
        (
            user["user_name"]
            for user in sql_users.get_all_users(conn)
            if user.get("user_name")
        ),
        key=str.casefold,
    )

    if request.method == "POST":
        source = request.form.get("source") or ""
        target = request.form.get("target") or ""
        if request.form.get("confirm") != "1":
            return _render_users(
                names, error="Operazione non confermata", source=source, target=target
            ), 400
        if source == admin:
            return _render_users(
                names,
                error="Non puoi eliminare il tuo account",
                source=source,
                target=target,
            ), 400
        try:
            sql_admin.merge_account(conn, source, target)
        except ValueError as exc:
            return _render_users(
                names, error=str(exc), source=source, target=target
            ), 400
        return redirect(url_for("admin_users", merged=source, into=target))

    return _render_users(
        names, merged=request.args.get("merged"), into=request.args.get("into")
    )
