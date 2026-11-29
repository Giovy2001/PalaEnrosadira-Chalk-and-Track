"""Test della Fase 4: upload, prese e messaggi di errore visibili."""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from PIL import Image

import global_values
import settings
from scripts import image_handler
from scripts.database_sql import sql_holds, sql_routes
from utils import auth


def _image_bytes(format_name: str = "JPEG") -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (70, 100), "white").save(buffer, format=format_name)
    return buffer.getvalue()


def _login(client, username: str) -> str:
    token = auth.issue_token(username)
    assert client.post("/backend_login", json={"auth_token": token}).status_code == 200
    return token


def test_upload_rejects_unsupported_mimetype(client, sample_user):
    token = auth.issue_token(sample_user)
    response = client.post(
        "/select_image",
        data={"image": (BytesIO(b"testo"), "wall.txt", "text/plain"), "auth_token": token},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert "Formato immagine non supportato" in response.get_data(as_text=True)


def test_upload_rejects_corrupt_image(client, sample_user):
    token = auth.issue_token(sample_user)
    data = _image_bytes("PNG")[:40]
    response = client.post(
        "/select_image",
        data={"image": (BytesIO(data), "wall.png", "image/png"), "auth_token": token},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert "immagine valida" in response.get_data().decode("utf-8")


def test_upload_rejects_oversized_file_with_visible_error(client, sample_user, app):
    token = auth.issue_token(sample_user)
    app.config["MAX_CONTENT_LENGTH"] = 128
    response = client.post(
        "/select_image",
        data={
            "image": (BytesIO(_image_bytes()), "wall.jpg", "image/jpeg"),
            "auth_token": token,
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 413
    assert "File troppo grande" in response.get_data(as_text=True)


def test_valid_png_upload_is_accepted(client, sample_user):
    _login(client, sample_user)
    response = client.post(
        "/select_image",
        data={
            "image": (BytesIO(_image_bytes("PNG")), "wall.png", "image/png"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 302
    with client.session_transaction() as session:
        assert session["pending_image_url"].endswith(".jpg")


def test_create_rejects_non_finite_hold(client, sample_user):
    _login(client, sample_user)
    response = client.post(
        "/select_image",
        data={
            "image": (BytesIO(_image_bytes()), "wall.jpg", "image/jpeg"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 302

    holds = [
        {
            "x": float("nan"),
            "y": 0.5,
            "size": 2,
            "progression_id": "start",
            "constraint_id": "normal",
        }
    ]
    response = client.post("/create_route", data={"jsonHolds": json.dumps(holds)})
    assert response.status_code == 400
    assert "Prese non valide" in response.get_data(as_text=True)
    assert not sql_routes.get_all_routes(global_values.get_connection())


def test_edit_holds_empty_returns_visible_error_and_keeps_previous(client, sample_user, sample_route):
    original = sql_holds.get_holds(global_values.get_connection(), sample_route)
    token = auth.issue_token(sample_user)
    response = client.post(
        f"/edit_holds_{sample_route}",
        data={"jsonHolds": "[]", "auth_token": token},
    )
    assert response.status_code == 400
    assert "almeno una presa" in response.get_data(as_text=True)
    assert sql_holds.get_holds(global_values.get_connection(), sample_route) == original


def test_image_delete_cannot_escape_images_directory():
    image_handler.init_local_database()
    images_dir = Path(settings.LOCAL_IMAGES_DIR).resolve()
    outside = images_dir.parent / f"outside-{uuid4()}.jpg"
    outside.write_bytes(b"not an image")
    try:
        image_handler.delete(f"../{outside.name}")
        assert outside.exists()
    finally:
        outside.unlink(missing_ok=True)


def test_templates_expose_ui_error_region_and_generated_urls(client):
    html = client.get("/").get_data(as_text=True)
    assert 'id="uiError"' in html
    assert "window.API_URLS" in html
    assert 'href="/static/css/body.css"' in html
    assert 'href="/archive"' in html
