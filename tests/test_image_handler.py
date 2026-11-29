"""Test della rete di sicurezza lato server per le immagini."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

import settings
from scripts import image_handler


@pytest.fixture(autouse=True)
def _local_backend():
    previous = image_handler.upload_function_name
    image_handler.init_local_database()
    yield
    image_handler.upload_function_name = previous


def _jpeg_bytes(size: tuple[int, int]) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, "white").save(buffer, format="JPEG")
    return buffer.getvalue()


def _saved_size(image_bytes: bytes) -> tuple[int, int]:
    url = image_handler.put("wall.jpg", image_bytes)
    path = Path(settings.LOCAL_IMAGES_DIR) / Path(url).name
    try:
        with Image.open(path) as saved:
            return saved.size
    finally:
        path.unlink(missing_ok=True)


def test_put_crops_to_7_10_without_upscaling_landscape():
    width, height = _saved_size(_jpeg_bytes((2000, 1000)))
    assert (width, height) == (700, 1000)


def test_put_downscales_and_crops_to_7_10_portrait():
    width, height = _saved_size(_jpeg_bytes((2000, 4000)))
    assert width == 1080
    assert abs(width / height - 7 / 10) < 0.01


def test_put_rejects_invalid_bytes():
    with pytest.raises(ValueError, match="immagine valida"):
        image_handler.put("wall.jpg", b"non sono un'immagine")


def test_select_image_page_loads_client_preprocessing(client):
    html = client.get("/select_image").get_data(as_text=True)
    assert 'id="uploadForm"' in html
    assert 'id="uploadInfo"' in html
    assert "/static/js/image_preprocess.js" in html
