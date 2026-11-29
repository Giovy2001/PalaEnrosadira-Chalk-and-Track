"""Trasferimento del profilo tra dispositivi e richiesta di recupero."""

from __future__ import annotations

from flask import make_response, redirect, render_template, request, url_for
from flask.typing import ResponseReturnValue

import global_values
import settings
from scripts.database_sql import sql_access, sql_users
from utils import auth

MAX_NOTE_LENGTH = 500
MAX_ACTIVE_TRANSFER_CODES = 5


def claim_page() -> ResponseReturnValue:
    """Mostra i moduli di riscatto e di richiesta ownership."""

    return render_template("claim.html")


def transfer_code() -> ResponseReturnValue:
    """Genera un codice monouso per portare il profilo su un altro dispositivo."""

    username = auth.require_user()
    conn = global_values.get_connection()
    if (
        sql_access.count_active_codes(conn, username, sql_access.KIND_TRANSFER)
        >= MAX_ACTIVE_TRANSFER_CODES
    ):
        return render_template(
            "transfer_code.html", error="Hai troppi codici attivi: attendi la loro scadenza"
        ), 429

    code = sql_access.create_code(
        conn, username, sql_access.KIND_TRANSFER, settings.TRANSFER_CODE_TTL
    )
    return render_template("transfer_code.html", code=code, username=username)


def redeem_code() -> ResponseReturnValue:
    """Scambia un codice transfer o claim con un token di accesso."""

    code = (request.form.get("code") or "").strip()
    if not code:
        return render_template("claim.html", error="Inserisci un codice"), 400

    conn = global_values.get_connection()
    access = sql_access.get_valid_code(conn, code)
    if access is None:
        existing = sql_access.get_code(conn, code)
        if existing and existing["used_at"]:
            message = "Codice già utilizzato"
        elif existing:
            message = "Codice scaduto"
        else:
            message = "Codice non valido o scaduto"
        return render_template("claim.html", error=message), 400
    if access["kind"] not in (sql_access.KIND_TRANSFER, sql_access.KIND_CLAIM):
        return render_template("claim.html", error="Codice non valido o scaduto"), 400

    user = sql_users.get_user(conn, access["username"])
    if not user.get("exist"):
        return render_template("claim.html", error="Profilo non disponibile"), 400

    if not sql_access.consume_code(conn, access["code_hash"]):
        return render_template("claim.html", error="Codice già utilizzato"), 400

    if access["kind"] == sql_access.KIND_CLAIM:
        sql_access.mark_request_redeemed(conn, access["code_hash"])

    token = auth.issue_token(access["username"])
    auth.login(access["username"], token)
    response = make_response(
        redirect(url_for("render_home_profile", username_recovered=access["username"]))
    )
    return auth.attach_token_cookie(response, token)


def request_ownership() -> ResponseReturnValue:
    """Invia una richiesta di recupero per un profilo già esistente."""

    raw_username = request.form.get("username") or ""
    note = (request.form.get("note") or "").strip()
    if len(note) > MAX_NOTE_LENGTH:
        return render_template(
            "claim.html",
            error=f"La nota non può superare {MAX_NOTE_LENGTH} caratteri",
            claim_username=raw_username,
            claim_note=note[:MAX_NOTE_LENGTH],
        ), 400

    try:
        username = sql_users.validate_new_username(raw_username)
    except ValueError as exc:
        return render_template(
            "claim.html",
            error=str(exc),
            claim_username=raw_username,
            claim_note=note,
        ), 400

    conn = global_values.get_connection()
    user = sql_users.get_user(conn, username)
    if not user.get("exist"):
        return render_template(
            "claim.html", error="Nome utente non trovato", claim_username=username, claim_note=note
        ), 400
    if not user.get("auth_token_hash"):
        return render_template(
            "claim.html",
            error="Questo profilo è storico: usa il recupero legacy",
            claim_username=username,
            claim_note=note,
        ), 400

    try:
        sql_access.create_request(conn, username, note)
    except ValueError as exc:
        return render_template(
            "claim.html", error=str(exc), claim_username=username, claim_note=note
        ), 400

    return render_template(
        "claim.html",
        success="Richiesta inviata: un amministratore la esaminerà",
    )
