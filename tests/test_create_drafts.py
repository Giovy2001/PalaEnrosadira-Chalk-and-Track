"""Test della lista di bozze: upload, riprendi, scarta e finalizza."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

from PIL import Image

import global_values
import settings
from scripts.database_sql import sql_pending, sql_routes, sql_users
from utils import auth


def _login(client, username: str) -> str:
    token = auth.issue_token(username)
    assert client.post("/backend_login", json={"auth_token": token}).status_code == 200
    return token


def _image_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (70, 100), "white").save(buffer, format="JPEG")
    return buffer.getvalue()


def _upload(client, token: str | None = None):
    data: dict = {"image": (BytesIO(_image_bytes()), "wall.jpg", "image/jpeg")}
    if token:
        data["auth_token"] = token
    return client.post("/select_image", data=data, content_type="multipart/form-data")


def _hold_payload() -> str:
    return json.dumps(
        [
            {
                "x": 0.5,
                "y": 0.5,
                "size": 2,
                "progression_id": "start",
                "constraint_id": "normal",
            }
        ]
    )


def test_upload_creates_draft_and_lists_it(client, sample_user):
    _login(client, sample_user)
    response = _upload(client)
    assert response.status_code == 302

    with client.session_transaction() as session:
        url = session["pending_image_url"]
        draft_id = session["pending_draft_id"]

    drafts = sql_pending.get_for_author(global_values.get_connection(), sample_user)
    assert len(drafts) == 1
    assert drafts[0]["draft_id"] == draft_id
    assert drafts[0]["image_url"] == url

    html = client.get("/select_image").get_data(as_text=True)
    assert "Foto in attesa" in html
    assert "Riprendi" in html
    assert "Scarta" in html


def test_resume_draft_sets_session_and_touches(client, sample_user):
    _login(client, sample_user)
    _upload(client)
    with client.session_transaction() as session:
        url = session["pending_image_url"]
        draft_id = session["pending_draft_id"]

    old = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    conn = global_values.get_connection()
    conn.cursor().execute(
        "UPDATE pending_images SET created_at = ? WHERE draft_id = ?", (old, draft_id)
    )
    conn.commit()

    response = client.get(f"/resume_image_{draft_id}")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/create_route")
    with client.session_transaction() as session:
        assert session["pending_image_url"] == url
        assert session["pending_draft_id"] == draft_id
    assert sql_pending.get_by_id(conn, draft_id)["created_at"] != old


def test_discard_removes_draft_and_image(client, sample_user):
    _login(client, sample_user)
    _upload(client)
    with client.session_transaction() as session:
        url = session["pending_image_url"]
        draft_id = session["pending_draft_id"]

    image_path = Path(settings.LOCAL_IMAGES_DIR) / Path(url).name
    assert image_path.is_file()

    response = client.post(f"/discard_image_{draft_id}")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/select_image")
    assert sql_pending.get_by_id(global_values.get_connection(), draft_id) is None
    assert not image_path.exists()
    with client.session_transaction() as session:
        assert "pending_image_url" not in session
        assert "pending_draft_id" not in session


def test_discard_requires_owner(client, conn, sample_user):
    sql_users.add_user(conn, {"user_name": "Altro", "user_color": 0})

    _login(client, sample_user)
    _upload(client)
    with client.session_transaction() as session:
        draft_id = session["pending_draft_id"]

    _login(client, "Altro")
    assert client.post(f"/discard_image_{draft_id}").status_code == 403
    assert sql_pending.get_by_id(conn, draft_id) is not None


def test_finalizing_route_removes_draft_but_keeps_image(client, sample_user):
    _login(client, sample_user)
    _upload(client)
    with client.session_transaction() as session:
        url = session["pending_image_url"]
        draft_id = session["pending_draft_id"]

    image_path = Path(settings.LOCAL_IMAGES_DIR) / Path(url).name
    assert image_path.is_file()

    assert client.post("/create_route", data={"jsonHolds": _hold_payload()}).status_code == 302
    saved = client.post(
        "/save_route", data={"routeName": "Via con bozza", "routeGrade": "6A"}
    )
    assert saved.status_code == 302

    conn = global_values.get_connection()
    assert sql_pending.get_by_id(conn, draft_id) is None
    assert image_path.is_file()
    assert any(route["image_url"] == url for route in sql_routes.get_all_routes(conn))


def test_discard_refuses_image_already_used_by_route(client, sample_user, sample_route):
    conn = global_values.get_connection()
    url = sql_routes.get_route(conn, sample_route)["image_url"]
    draft = sql_pending.add(conn, sample_user, url)

    _login(client, sample_user)
    response = client.post(f"/discard_image_{draft['draft_id']}")
    assert response.status_code == 400
    assert "già associata" in response.get_data(as_text=True)
    assert sql_pending.get_by_id(conn, draft["draft_id"]) is not None
