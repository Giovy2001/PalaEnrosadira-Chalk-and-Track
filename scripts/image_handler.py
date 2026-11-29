"""Gestione delle immagini delle route: filesystem locale o Vercel Blob."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import settings
import vercel_blob
from PIL import Image, ImageOps

upload_function_name: str = ""


def init_glob_database() -> None:
    """Configura Vercel Blob come backend di storage."""

    global upload_function_name
    upload_function_name = "blob"


def init_local_database() -> None:
    """Configura il filesystem locale come backend di storage."""

    global upload_function_name
    upload_function_name = "local"


def _require_backend() -> str:
    """Verifica che il backend di storage sia stato inizializzato."""

    if upload_function_name not in UPLOAD_FUNCTIONS:
        raise RuntimeError("ImageHandler non inizializzato o backend sconosciuto")
    return upload_function_name


def _safe_name(image_full_name: str) -> str:
    """Sanitizza il nome file ricevuto dal client."""

    name = Path(str(image_full_name or "image")).stem
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")
    return name[:60] or "image"


def put(image_full_name: str, image_data: bytes) -> str:
    """Processa e salva un'immagine, restituendone URL/percorso."""

    _require_backend()
    if not image_data:
        raise ValueError("File immagine vuoto")

    image_name = _safe_name(image_full_name)
    try:
        # verify() controlla l'integrità del file; serve una seconda apertura
        # perché dopo verify() il contenuto non è più leggibile.
        with Image.open(BytesIO(image_data)) as probe:
            image_format = probe.format
            probe.verify()
        if image_format not in settings.ALLOWED_UPLOAD_FORMATS.values():
            raise ValueError("Formato immagine non supportato")

        with Image.open(BytesIO(image_data)) as loaded:
            loaded.load()
            img = ImageOps.exif_transpose(loaded)
            if img.mode != "RGB":
                img = img.convert("RGB")
            img = img.copy()

        cropped_img = crop(img)
        max_width = 1080
        width, height = cropped_img.size
        if width > max_width:
            new_height = max(1, int((max_width / width) * height))
            cropped_img = cropped_img.resize((max_width, new_height), Image.LANCZOS)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Il file caricato non è un'immagine valida") from exc

    return UPLOAD_FUNCTIONS[upload_function_name](image_name, cropped_img)


def list_items() -> list[dict]:
    """Elenca URL e data di caricamento delle immagini salvate."""

    backend = _require_backend()
    if backend == "blob":
        items: list[dict] = []
        cursor = None
        # Limite di sicurezza per evitare loop infiniti in caso di API anomalo.
        for _ in range(100):
            options = {"limit": 1000}
            if cursor:
                options["cursor"] = cursor
            response = vercel_blob.list(options)
            items.extend(
                {
                    "url": entry["url"],
                    "uploaded_at": entry.get("uploadedAt"),
                }
                for entry in response.get("blobs", [])
            )
            cursor = response.get("cursor")
            if not cursor:
                return items
        # Una paginazione incompleta non può essere usata per cancellare file.
        raise RuntimeError("Elenco immagini incompleto: paginazione non terminata")

    items = []
    for path in Path(settings.LOCAL_IMAGES_DIR).glob("*"):
        if not path.is_file():
            continue
        uploaded = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
        items.append({"url": path.as_posix(), "uploaded_at": uploaded.isoformat()})
    return items


def list() -> list[str]:
    """Elenca tutti gli URL/percorsi delle immagini salvate."""

    return [item["url"] for item in list_items()]


def delete(image_url: str) -> None:
    """Elimina un'immagine dal backend configurato."""

    backend = _require_backend()
    if not image_url:
        return
    if backend == "blob":
        parsed = urlparse(str(image_url))
        if parsed.scheme != "https" or not parsed.netloc or ".." in parsed.path:
            return
        vercel_blob.delete(image_url)
        return

    # Usa solo il nome file: un URL DB manipolato non può uscire dalla cartella.
    name = Path(str(image_url).replace("\\", "/")).name
    if name in ("", ".", ".."):
        return
    images_dir = Path(settings.LOCAL_IMAGES_DIR).resolve()
    path = (images_dir / name).resolve()
    if path.parent != images_dir or not path.is_file():
        return
    path.unlink()


def local_commit(image_name: str, img: Image.Image) -> str:
    """Salva l'immagine su disco e restituisce il percorso relativo."""

    images_dir = Path(settings.LOCAL_IMAGES_DIR)
    images_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{image_name}_{uuid4()}.jpg"
    path = images_dir / filename
    img.save(path, format="JPEG", quality=85, optimize=True)
    return f"static/local_database/Images/{filename}"


def blob_commit(image_name: str, img: Image.Image) -> str:
    """Carica l'immagine su Vercel Blob e restituisce il suo URL."""

    buffer = BytesIO()
    img.save(buffer, format="JPEG", quality=85, optimize=True)
    response = vercel_blob.put(
        f"{image_name}.jpg", buffer.getvalue(), {"addRandomSuffix": "true"}
    )
    return response["url"]


def crop(img: Image.Image) -> Image.Image:
    """Ritaglia al centro con proporzione 7:10 (width:height)."""

    width, height = img.size
    target_ratio = 7 / 10
    current_ratio = width / height
    if current_ratio > target_ratio:
        new_width = int(height * target_ratio)
        new_height = height
    else:
        new_width = width
        new_height = int(width / target_ratio)

    left = (width - new_width) // 2
    top = (height - new_height) // 2
    return img.crop((left, top, left + new_width, top + new_height))


UPLOAD_FUNCTIONS: dict[str, Callable[[str, Image.Image], str]] = {
    "blob": blob_commit,
    "local": local_commit,
}
