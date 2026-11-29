"""Codici monouso e richieste di recupero ownership dei profili."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import libsql

from scripts.database_sql.transaction import atomic

KIND_TRANSFER = "transfer"
KIND_CLAIM = "claim"

STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"
STATUS_REDEEMED = "redeemed"

CODE_COLUMNS = (
    "code_hash",
    "username",
    "kind",
    "created_at",
    "expires_at",
    "used_at",
    "created_by",
)
REQUEST_COLUMNS = (
    "request_id",
    "username",
    "note",
    "status",
    "created_at",
    "resolved_at",
    "resolved_by",
    "code_hash",
    "redeemed_at",
)


def _utc_now() -> datetime:
    """Restituisce l'istante corrente in UTC."""

    return datetime.now(timezone.utc)


def _hash_code(code: str) -> str:
    """Restituisce l'hash SHA-256 del codice, mai salvato in chiaro."""

    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def _format_code(row: tuple) -> dict:
    """Converte una riga di access_codes in dizionario."""

    return {column: row[index] for index, column in enumerate(CODE_COLUMNS)}


def _format_request(row: tuple) -> dict:
    """Converte una riga di claim_requests in dizionario."""

    return {column: row[index] for index, column in enumerate(REQUEST_COLUMNS)}


def _insert_code(
    cursor: libsql.Cursor,
    code: str,
    username: str,
    kind: str,
    ttl_seconds: int,
    created_by: str | None,
) -> None:
    """Inserisce un codice usando il cursor fornito."""

    now = _utc_now().isoformat()
    expires = (_utc_now() + timedelta(seconds=ttl_seconds)).isoformat()
    cursor.execute(
        "INSERT INTO access_codes "
        "(code_hash, username, kind, created_at, expires_at, used_at, created_by) "
        "VALUES (?, ?, ?, ?, ?, NULL, ?)",
        (_hash_code(code), username, kind, now, expires, created_by),
    )


### GETS


def get_valid_code(conn: libsql.Connection, code: str) -> dict | None:
    """Restituisce un codice ancora valido e non utilizzato."""

    if not isinstance(code, str) or not code.strip():
        return None
    row = conn.cursor().execute(
        f"SELECT {', '.join(CODE_COLUMNS)} FROM access_codes "
        "WHERE code_hash = ? AND used_at IS NULL AND expires_at > ?",
        (_hash_code(code.strip()), _utc_now().isoformat()),
    ).fetchone()
    return _format_code(row) if row else None


def get_code(conn: libsql.Connection, code: str) -> dict | None:
    """Restituisce un codice anche se usato o scaduto, per messaggi mirati."""

    if not isinstance(code, str) or not code.strip():
        return None
    row = conn.cursor().execute(
        f"SELECT {', '.join(CODE_COLUMNS)} FROM access_codes WHERE code_hash = ?",
        (_hash_code(code.strip()),),
    ).fetchone()
    return _format_code(row) if row else None


def count_active_codes(conn: libsql.Connection, username: str, kind: str) -> int:
    """Conta i codici non ancora usati e non scaduti di un utente."""

    row = conn.cursor().execute(
        "SELECT COUNT(*) FROM access_codes "
        "WHERE username = ? AND kind = ? AND used_at IS NULL AND expires_at > ?",
        (username, kind, _utc_now().isoformat()),
    ).fetchone()
    return int(row[0]) if row else 0


def list_requests(conn: libsql.Connection) -> list[dict]:
    """Restituisce tutte le richieste, dalla più recente."""

    rows = conn.cursor().execute(
        f"SELECT {', '.join(REQUEST_COLUMNS)} FROM claim_requests ORDER BY request_id DESC"
    ).fetchall()
    return [_format_request(row) for row in rows]


def get_request(conn: libsql.Connection, request_id: int) -> dict | None:
    """Restituisce una richiesta per ID, oppure None."""

    row = conn.cursor().execute(
        f"SELECT {', '.join(REQUEST_COLUMNS)} FROM claim_requests WHERE request_id = ?",
        (request_id,),
    ).fetchone()
    return _format_request(row) if row else None


### SETS


def create_code(
    conn: libsql.Connection,
    username: str,
    kind: str,
    ttl_seconds: int,
    created_by: str | None = None,
) -> str:
    """Crea un codice monouso e lo restituisce in chiaro una sola volta."""

    if kind not in (KIND_TRANSFER, KIND_CLAIM):
        raise ValueError("Tipo di codice non valido")
    code = secrets.token_urlsafe(32)
    with atomic(conn) as cursor:
        _insert_code(cursor, code, username, kind, ttl_seconds, created_by)
    return code


def consume_code(conn: libsql.Connection, code_hash: str) -> bool:
    """Segna un codice come usato; False se era già usato o scaduto."""

    with atomic(conn) as cursor:
        cursor.execute(
            "UPDATE access_codes SET used_at = ? "
            "WHERE code_hash = ? AND used_at IS NULL AND expires_at > ?",
            (_utc_now().isoformat(), code_hash, _utc_now().isoformat()),
        )
        return cursor.rowcount > 0


def create_request(conn: libsql.Connection, username: str, note: str) -> int:
    """Crea una richiesta di ownership, evitando duplicati e spam."""

    with atomic(conn) as cursor:
        pending = cursor.execute(
            f"SELECT request_id FROM claim_requests WHERE username = ? AND status = ?",
            (username, STATUS_PENDING),
        ).fetchone()
        if pending:
            raise ValueError("Esiste già una richiesta in attesa per questo nome")

        since = (_utc_now() - timedelta(hours=24)).isoformat()
        recent = cursor.execute(
            "SELECT request_id FROM claim_requests "
            "WHERE username = ? AND created_at > ? ORDER BY request_id DESC LIMIT 1",
            (username, since),
        ).fetchone()
        if recent:
            raise ValueError("Hai già inviato una richiesta nelle ultime 24 ore")

        cursor.execute(
            "INSERT INTO claim_requests (username, note, status, created_at) "
            "VALUES (?, ?, ?, ?)",
            (username, note.strip(), STATUS_PENDING, _utc_now().isoformat()),
        )
        return cursor.lastrowid


def decide_request(
    conn: libsql.Connection,
    request_id: int,
    decision: str,
    admin_username: str,
    claim_ttl: int,
) -> str | None:
    """Approva o rifiuta una richiesta; per l'approvazione restituisce il codice."""

    if decision not in ("approve", "reject"):
        raise ValueError("Decisione non valida")

    with atomic(conn) as cursor:
        row = cursor.execute(
            f"SELECT {', '.join(REQUEST_COLUMNS)} FROM claim_requests WHERE request_id = ?",
            (request_id,),
        ).fetchone()
        if not row:
            raise ValueError("Richiesta non trovata")
        request_data = _format_request(row)
        if request_data["status"] != STATUS_PENDING:
            raise ValueError("Questa richiesta è già stata evasa")

        now = _utc_now().isoformat()
        if decision == "reject":
            cursor.execute(
                "UPDATE claim_requests SET status = ?, resolved_at = ?, resolved_by = ? "
                "WHERE request_id = ?",
                (STATUS_REJECTED, now, admin_username, request_id),
            )
            return None

        code = secrets.token_urlsafe(32)
        _insert_code(cursor, code, request_data["username"], KIND_CLAIM, claim_ttl, admin_username)
        cursor.execute(
            "UPDATE claim_requests "
            "SET status = ?, resolved_at = ?, resolved_by = ?, code_hash = ? "
            "WHERE request_id = ?",
            (STATUS_APPROVED, now, admin_username, _hash_code(code), request_id),
        )
        return code


def mark_request_redeemed(conn: libsql.Connection, code_hash: str) -> None:
    """Segna come riscattata la richiesta associata al codice."""

    with atomic(conn) as cursor:
        cursor.execute(
            "UPDATE claim_requests SET status = ?, redeemed_at = ? "
            "WHERE code_hash = ? AND status = ?",
            (STATUS_REDEEMED, _utc_now().isoformat(), code_hash, STATUS_APPROVED),
        )


### INIT


def create_tables_sql() -> tuple[str, str]:
    """DDL delle tabelle, usata anche dalle migrazioni."""

    return (
        """CREATE TABLE IF NOT EXISTS access_codes(
            code_hash TEXT PRIMARY KEY,
            username TEXT NOT NULL,
            kind TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            used_at TEXT,
            created_by TEXT
        )""",
        """CREATE TABLE IF NOT EXISTS claim_requests(
            request_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            note TEXT,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            resolved_at TEXT,
            resolved_by TEXT,
            code_hash TEXT,
            redeemed_at TEXT
        )""",
    )


def init_access_tables(conn: libsql.Connection) -> None:
    """Crea le tabelle di accesso se non esistono già."""

    for statement in create_tables_sql():
        conn.cursor().execute(statement)
    conn.commit()
