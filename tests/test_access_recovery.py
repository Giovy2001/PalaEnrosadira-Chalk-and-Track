"""Test del trasferimento tra dispositivi e del recupero con admin."""

from __future__ import annotations

import re

import global_values
import settings
from scripts.database_sql import sql_access, sql_users
from utils import auth


def _create_user(client, username: str) -> str:
    response = client.post("/create_user", data={"username-input": username})
    assert response.status_code == 302
    with client.session_transaction() as session:
        return session["auth_token"]


def _extract_code(html: str, element_id: str) -> str:
    match = re.search(rf'id="{element_id}"[^>]*>([^<]+)<', html)
    assert match is not None
    return match.group(1).strip()


def test_transfer_code_restores_profile_on_another_client(client, app):
    _create_user(client, "Owner")

    response = client.post("/transfer_code")
    assert response.status_code == 200
    code = _extract_code(response.get_data(as_text=True), "transferCode")

    other = app.test_client()
    redeemed = other.post("/claim/redeem", data={"code": code})
    assert redeemed.status_code == 302
    assert redeemed.headers["Location"].endswith("/profile?username_recovered=Owner")
    assert any("chalk_and_track_token=" in value for value in redeemed.headers.getlist("Set-Cookie"))

    with other.session_transaction() as session:
        assert session["username"] == "Owner"
        assert auth.verify_token(session["auth_token"]) == "Owner"

    # Il dispositivo originale resta autenticato.
    assert client.get("/profile").status_code == 200
    assert "Codice per un altro dispositivo" in client.get("/profile").get_data(as_text=True)

    again = app.test_client()
    reused = again.post("/claim/redeem", data={"code": code})
    assert reused.status_code == 400
    assert "già utilizzato" in reused.get_data(as_text=True)


def test_transfer_code_page_uses_result_card_layout(client):
    _create_user(client, "Owner")

    html = client.post("/transfer_code").get_data(as_text=True)

    assert 'class="page narrow-page transfer-page"' in html
    assert 'class="transfer-result__mark"' in html
    assert "<strong>Owner</strong>" in html
    assert 'id="transferCode"' in html
    assert 'id="copyTransferCode"' in html
    assert 'class="btn__label" aria-live="polite">Copia codice' in html
    assert "/static/css/transfer.css" in html
    assert "Codice di trasferimento" in html


def test_redeem_rejects_unknown_code(client):
    response = client.post("/claim/redeem", data={"code": "codice-inesistente"})
    assert response.status_code == 400
    assert "non valido o scaduto" in response.get_data(as_text=True)


def test_expired_transfer_code_is_rejected(client, app, conn):
    _create_user(client, "Owner")
    code = sql_access.create_code(
        conn, "Owner", sql_access.KIND_TRANSFER, -1
    )
    response = app.test_client().post("/claim/redeem", data={"code": code})
    assert response.status_code == 400
    assert "scaduto" in response.get_data(as_text=True)


def test_duplicate_username_offers_recovery_link(client, sample_user):
    client.post("/create_user", data={"username-input": sample_user})
    response = client.post("/create_user", data={"username-input": sample_user})
    assert response.status_code == 400
    assert "già in uso" in response.get_data(as_text=True)
    assert "/claim" in response.get_data(as_text=True)


def test_claim_request_is_deduplicated(client, app, conn):
    _create_user(client, "Taken")
    requester = app.test_client()

    response = requester.post(
        "/claim/request", data={"username": "Taken", "note": "Sono io"}
    )
    assert response.status_code == 200
    assert "Richiesta inviata" in response.get_data(as_text=True)

    duplicate = requester.post("/claim/request", data={"username": "Taken", "note": ""})
    assert duplicate.status_code == 400
    assert "già una richiesta" in duplicate.get_data(as_text=True)

    requests = sql_access.list_requests(conn)
    assert len(requests) == 1
    assert requests[0]["username"] == "Taken"
    assert requests[0]["status"] == sql_access.STATUS_PENDING


def test_admin_area_requires_configured_admin(client, app, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))
    _create_user(client, "Owner")
    assert client.get("/admin/claims").status_code == 403

    admin = app.test_client()
    _create_user(admin, "Admin")
    assert admin.get("/admin/claims").status_code == 200
    assert "Richieste di recupero" in admin.get("/admin/claims").get_data(as_text=True)


def test_admin_approval_and_redeem_rotate_token(client, app, conn, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))

    owner = app.test_client()
    old_token = _create_user(owner, "Owner")

    requester = app.test_client()
    requester.post("/claim/request", data={"username": "Owner", "note": "Telefono perso"})
    request_id = sql_access.list_requests(conn)[0]["request_id"]

    admin = app.test_client()
    _create_user(admin, "Admin")
    decision = admin.post(f"/admin/claim/{request_id}", data={"decision": "approve"})
    assert decision.status_code == 200
    code = _extract_code(decision.get_data(as_text=True), "claimCode")

    # L'approvazione da sola non disconnette nessuno.
    assert auth.verify_token(old_token) == "Owner"

    recovered = app.test_client()
    redeemed = recovered.post("/claim/redeem", data={"code": code})
    assert redeemed.status_code == 302
    assert auth.verify_token(old_token) is None

    with recovered.session_transaction() as session:
        assert session["username"] == "Owner"
        assert auth.verify_token(session["auth_token"]) == "Owner"

    assert sql_access.get_request(conn, request_id)["status"] == sql_access.STATUS_REDEEMED


def test_admin_rejection_creates_no_code(client, app, conn, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_USERS", ("Admin",))
    _create_user(client, "Owner")

    app.test_client().post("/claim/request", data={"username": "Owner", "note": ""})
    request_id = sql_access.list_requests(conn)[0]["request_id"]

    admin = app.test_client()
    _create_user(admin, "Admin")
    response = admin.post(f"/admin/claim/{request_id}", data={"decision": "reject"})
    assert response.status_code == 302
    assert "rejected=" in response.headers["Location"]

    request_data = sql_access.get_request(conn, request_id)
    assert request_data["status"] == sql_access.STATUS_REJECTED
    assert request_data["code_hash"] is None
    assert sql_users.get_user(global_values.get_connection(), "Owner")["exist"] is True
