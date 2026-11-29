"""Operazioni amministrative che attraversano più tabelle.

L'unione di due account è una sola transazione: nessun dato può restare a
metà se una delle istruzioni fallisce.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import libsql

from scripts.database_sql import sql_pending, sql_routes, sql_users
from scripts.database_sql.transaction import atomic


def merge_account(conn: libsql.Connection, source: str, target: str) -> dict:
    """Unisce ``source`` in ``target``, eliminando il primo account.

    Vengono trasferiti route, bozze foto, punti e blocchi completati. Il colore
    e il token di ``target`` restano invariati. I codici di accesso e le
    richieste di recupero di ``source`` vengono revocati: sono credenziali
    legate al vecchio nome e non devono diventare valide per il nuovo account.

    Raises:
        ValueError: se i nomi non sono validi, uguali o non esistono.
    """

    source_name = sql_users.validate_new_username(source)
    target_name = sql_users.validate_new_username(target)
    if source_name == target_name:
        raise ValueError("Scegli due account diversi")

    from_user = sql_users.get_user(conn, source_name)
    to_user = sql_users.get_user(conn, target_name)
    if not from_user.get("exist") or not to_user.get("exist"):
        raise ValueError("Uno degli account selezionati non esiste")

    route_count = len(sql_routes.get_routes_from_author(conn, source_name))
    draft_count = len(sql_pending.get_for_author(conn, source_name))

    completed = list(to_user.get("serialized_completed_routes") or [])
    for route_id in from_user.get("serialized_completed_routes") or []:
        if route_id not in completed:
            completed.append(route_id)

    points = int(to_user.get("points") or 0) + int(from_user.get("points") or 0)
    today = datetime.now(timezone.utc).date().isoformat()

    with atomic(conn) as cursor:
        # Le immagini restano dovunque siano: cambia solo il proprietario delle
        # righe che le referenziano.
        cursor.execute(
            "UPDATE routes SET author = ? WHERE author = ?", (target_name, source_name)
        )
        cursor.execute(
            "UPDATE pending_images SET author = ? WHERE author = ?",
            (target_name, source_name),
        )
        cursor.execute(
            "UPDATE users SET points = ?, serialized_completed_routes = ?, "
            "last_seen_date = ? WHERE user_name = ?",
            (points, json.dumps(completed), today, target_name),
        )
        cursor.execute("DELETE FROM access_codes WHERE username = ?", (source_name,))
        cursor.execute("DELETE FROM claim_requests WHERE username = ?", (source_name,))
        # Ultima: a questo punto nessuna tabella referenzia più il vecchio nome.
        cursor.execute("DELETE FROM users WHERE user_name = ?", (source_name,))

    return {
        "routes": route_count,
        "drafts": draft_count,
        "points": points,
        "completed": len(completed),
    }
