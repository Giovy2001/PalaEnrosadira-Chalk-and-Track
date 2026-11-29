"""Area admin: approvazione delle richieste di recupero profilo."""

from __future__ import annotations

from flask import abort, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue

import global_values
import settings
from scripts.database_sql import sql_access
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
