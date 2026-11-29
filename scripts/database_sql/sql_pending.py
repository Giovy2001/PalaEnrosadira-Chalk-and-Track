"""Accesso alla tabella delle immagini caricate ma non ancora finalizzate."""

from __future__ import annotations

from datetime import datetime, timezone

import libsql

from scripts.database_sql.transaction import atomic

TABLE_STRUCTURE = (
    "draft_id",
    "author",
    "image_url",
    "created_at",
)


def _now() -> str:
    """Restituisce l'istante corrente UTC in formato ISO 8601."""

    return datetime.now(timezone.utc).isoformat()


def format_table(row: tuple) -> dict:
    """Converte una riga del database in dizionario."""

    return {
        column: row[index]
        for index, column in enumerate(TABLE_STRUCTURE)
        if index < len(row)
    }


### GETS


def get_all(conn: libsql.Connection) -> list[dict]:
    """Restituisce tutte le bozze, dalla più recente alla più vecchia."""

    cursor = conn.cursor()
    rows = cursor.execute(
        "SELECT * FROM pending_images ORDER BY created_at DESC, draft_id DESC"
    ).fetchall()
    return [format_table(row) for row in rows]


def get_for_author(conn: libsql.Connection, author: str) -> list[dict]:
    """Restituisce le bozze di un utente, dalla più recente alla più vecchia."""

    if not author:
        return []
    cursor = conn.cursor()
    rows = cursor.execute(
        "SELECT * FROM pending_images WHERE author = ? "
        "ORDER BY created_at DESC, draft_id DESC",
        (author,),
    ).fetchall()
    return [format_table(row) for row in rows]


def get_by_id(conn: libsql.Connection, draft_id: int) -> dict | None:
    """Restituisce una bozza per ID, oppure None se non esiste."""

    cursor = conn.cursor()
    row = cursor.execute(
        "SELECT * FROM pending_images WHERE draft_id = ?", (draft_id,)
    ).fetchone()
    return format_table(row) if row else None


def get_by_url(conn: libsql.Connection, image_url: str) -> dict | None:
    """Restituisce la bozza associata a un URL, oppure None."""

    if not image_url:
        return None
    cursor = conn.cursor()
    row = cursor.execute(
        "SELECT * FROM pending_images WHERE image_url = ?", (image_url,)
    ).fetchone()
    return format_table(row) if row else None


### SETS


def add(conn: libsql.Connection, author: str, image_url: str) -> dict:
    """Inserisce una bozza e la restituisce con il suo ID."""

    if not isinstance(author, str) or not author.strip():
        raise ValueError("Autore della bozza obbligatorio")
    if not isinstance(image_url, str) or not image_url.strip():
        raise ValueError("Immagine della bozza obbligatoria")

    image_url = image_url.strip()
    if get_by_url(conn, image_url) is not None:
        raise ValueError("Immagine già presente tra le bozze")

    try:
        with atomic(conn) as cursor:
            cursor.execute(
                "INSERT INTO pending_images(author, image_url, created_at) VALUES (?,?,?)",
                (author.strip(), image_url, _now()),
            )
            draft_id = cursor.lastrowid
    except libsql.Error as exc:
        raise RuntimeError("Impossibile salvare la bozza") from exc

    draft = get_by_id(conn, draft_id)
    if draft is None:
        raise ValueError("Bozza non trovata dopo l'inserimento")
    return draft


def touch(conn: libsql.Connection, draft_id: int) -> None:
    """Aggiorna la data della bozza: l'utente ci sta lavorando ancora."""

    with atomic(conn) as cursor:
        cursor.execute(
            "UPDATE pending_images SET created_at = ? WHERE draft_id = ?",
            (_now(), draft_id),
        )


### DELETES


def delete(conn: libsql.Connection, draft_id: int) -> None:
    """Cancella una bozza dal database, senza toccare l'immagine."""

    with atomic(conn) as cursor:
        cursor.execute("DELETE FROM pending_images WHERE draft_id = ?", (draft_id,))


def delete_by_url(conn: libsql.Connection, image_url: str) -> None:
    """Cancella la bozza associata a un URL, senza toccare l'immagine."""

    with atomic(conn) as cursor:
        cursor.execute(
            "DELETE FROM pending_images WHERE image_url = ?", (image_url,)
        )


### INIT


def init_pending_images_table(conn: libsql.Connection) -> None:
    """Crea la tabella bozze se non esiste già."""

    conn.cursor().execute(
        """CREATE TABLE IF NOT EXISTS pending_images(
        draft_id INTEGER PRIMARY KEY AUTOINCREMENT,
        author TEXT NOT NULL,
        image_url TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL,
        FOREIGN KEY (author) REFERENCES users(user_name) ON DELETE CASCADE
    )"""
    )
    conn.commit()
