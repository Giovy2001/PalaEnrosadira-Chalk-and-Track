"""Serverless cron: rimuove bozze scadute e immagini non referenziate."""

from __future__ import annotations

import hmac
import logging
from datetime import datetime, timedelta, timezone

import global_values
import settings
from flask import Flask, abort, jsonify, request
from flask.typing import ResponseReturnValue
from scripts import image_handler
from scripts.database_sql import sql_pending, sql_routes

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _normalize(url: str) -> str:
    """Normalizza un percorso o URL per confronti case-insensitive."""

    return str(url).replace("\\", "/").lower()


def _parse_timestamp(value: object) -> datetime | None:
    """Converte un timestamp ISO in UTC, oppure None se non valido."""

    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def database_cleanup() -> int:
    """Rimuove bozze scadute e immagini orfane, contando le azioni."""

    conn = global_values.get_connection()
    try:
        items = image_handler.list_items()
    except RuntimeError:
        # Un elenco parziale non può essere usato per cancellare file.
        logger.warning("Elenco immagini incompleto: pulizia annullata")
        return 0

    routes = sql_routes.get_all_routes(conn)
    drafts = sql_pending.get_all(conn)
    # Se l'elenco immagini è vuoto per un errore temporaneo del backend,
    # non cancellare nulla: è più sicuro non fare nulla e riprovare.
    if (routes or drafts) and not items:
        logger.warning("Nessuna immagine trovata: pulizia annullata")
        return 0

    database_urls = {
        _normalize(entry["image_url"])
        for entry in routes
        if entry.get("image_url")
    }
    draft_urls = {
        _normalize(draft["image_url"])
        for draft in drafts
        if draft.get("image_url")
    }
    protected = database_urls | draft_urls
    normalized_items = {_normalize(item["url"]): item for item in items}
    cutoff = datetime.now(timezone.utc) - timedelta(
        days=settings.PENDING_IMAGE_TTL_DAYS
    )

    cleanup_actions = 0
    for draft in drafts:
        created = _parse_timestamp(draft.get("created_at"))
        if created is None or created >= cutoff:
            continue
        url = draft["image_url"]
        normalized = _normalize(url)
        # Una foto finalizzata non va mai cancellata: togliamo solo la bozza.
        if normalized in database_urls or normalized not in normalized_items:
            logger.info("Cancello bozza orfana %s", draft["draft_id"])
            sql_pending.delete(conn, draft["draft_id"])
            cleanup_actions += 1
            continue
        logger.info("Cancello bozza scaduta %s", draft["draft_id"])
        sql_pending.delete(conn, draft["draft_id"])
        try:
            image_handler.delete(url)
        except (ValueError, RuntimeError):
            logger.warning("Impossibile eliminare l'immagine %s", url, exc_info=True)
        cleanup_actions += 1

    for item in items:
        url = item["url"]
        if _normalize(url) in protected:
            continue
        uploaded = _parse_timestamp(item.get("uploaded_at"))
        if uploaded is None or uploaded >= cutoff:
            continue
        logger.info("Cancello immagine orfana %s", url)
        try:
            image_handler.delete(url)
        except (ValueError, RuntimeError):
            logger.warning("Impossibile eliminare l'immagine %s", url, exc_info=True)
            continue
        cleanup_actions += 1

    return cleanup_actions


app = Flask(__name__)


@app.get("/api/database_cleanup")
def init_cron() -> ResponseReturnValue:
    """Esegue la pulizia solo se il segreto del cron è presente nella richiesta."""

    authorization = request.headers.get("Authorization", "")
    provided_secrets = (
        authorization.removeprefix("Bearer "),
        request.headers.get("x-vercel-cron-secret"),
        request.headers.get("x-cron-secret"),
        request.headers.get("x-vercel-cron"),
    )
    if not settings.CRON_SECRET:
        logger.error("CRON_SECRET non configurato: pulizia disabilitata")
        abort(401)
    if not any(
        hmac.compare_digest(str(secret), str(settings.CRON_SECRET))
        for secret in provided_secrets
        if secret
    ):
        abort(401)

    logger.info("Received cleanup request at /api/database_cleanup")
    # La modalità remota viene forzata: il filesystem di Vercel è read-only.
    global_values.load_database("turso")
    cleanup_actions = database_cleanup()
    logger.info("Database cleanup completed with %d actions", cleanup_actions)
    return jsonify({"status": "ok", "cleanup_actions": cleanup_actions})
