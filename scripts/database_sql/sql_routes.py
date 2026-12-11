"""Accesso alla tabella routes."""

from __future__ import annotations

import difflib
import unicodedata
from datetime import datetime, timezone

import libsql

from scripts.database_sql import sql_holds
from scripts.database_sql.transaction import atomic

FUZZY_THRESHOLD = 0.6

EDITABLE_FIELDS = {
    "route_name",
    "route_grade",
    "route_description",
    "image_url",
    "author",
    "archived",
}
TABLE_STRUCTURE = (
    "route_id",
    "route_name",
    "author",
    "creation_date",
    "route_grade",
    "route_description",
    "image_url",
    "archived",
    "parent_route_id",
)


def _today() -> str:
    """Restituisce la data corrente UTC in formato ISO 8601."""

    return datetime.now(timezone.utc).date().isoformat()


def format_table(route_object: tuple) -> dict:
    """Converte una riga del database in dizionario."""

    route = {
        column: route_object[index]
        for index, column in enumerate(TABLE_STRUCTURE)
        if index < len(route_object)
    }
    # Le righe create prima della migrazione non hanno la colonna: uno stato
    # mancante equivale a "non archiviata".
    route["archived"] = route.get("archived") in (1, True, "1")
    return route


### GETS


def get_all_routes(conn: libsql.Connection) -> list[dict]:
    """Restituisce tutte le route, dalla più recente alla più vecchia."""

    cursor = conn.cursor()
    routes = cursor.execute(
        "SELECT * FROM routes ORDER BY creation_date DESC, route_id DESC"
    ).fetchall()
    return [format_table(route) for route in routes]


def _normalize_text(value: str) -> str:
    """Testo minuscolo e senza accenti, per confronti tolleranti."""

    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char)).strip()


def _fuzzy_score(query: str, text: str) -> float:
    """Similarità tra query e testo, con scorciatoie per casi esatti."""

    if not query:
        return 1.0
    if query == text:
        return 1.0
    if query in text:
        return 0.95

    score = difflib.SequenceMatcher(None, query, text).ratio()
    # Confronta anche le singole parole: un refuso nel nome di una via deve
    # trovare la via anche quando il testo contiene molte altre parole.
    for word in text.split():
        if query == word:
            return 0.95
        score = max(score, difflib.SequenceMatcher(None, query, word).ratio())
    return score


def search_routes(
    conn: libsql.Connection,
    *,
    author: str | None = None,
    name: str | None = None,
    grade: str | None = None,
    excluded_ids: list[int] | None = None,
    limit: int | None = None,
    fuzzy: bool = False,
    archived: bool | None = None,
    include_parts: bool = False,
) -> list[dict]:
    """Filtra le route con parametri legati, evitando SQL costruito a mano.

    ``archived`` (None = tutte) permette di separare il feed delle vie attive
    dall'archivio storico. Le foto aggiuntive (``parent_route_id`` valorizzato)
    sono escluse per default: appartengono a un blocco e non sono blocchi.

    Con ``fuzzy=True`` autore e nome vengono confrontati in Python tramite
    ``difflib``: nessuna estensione SQL (FTS5/REGEXP) necessaria su Turso.
    Grado, esclusioni e ordinamento restano nel database; il limite viene
    applicato dopo il ranking.
    """

    conditions: list[str] = []
    values: list = []

    if not include_parts:
        conditions.append("parent_route_id IS NULL")

    if not fuzzy:
        if author:
            conditions.append("author = ?")
            values.append(author)
        if name:
            conditions.append("route_name LIKE ?")
            values.append(f"%{name}%")
    if grade:
        conditions.append("route_grade = ?")
        values.append(grade)
    if excluded_ids:
        placeholders = ", ".join("?" for _ in excluded_ids)
        conditions.append(f"route_id NOT IN ({placeholders})")
        values.extend(excluded_ids)
    if archived is not None:
        conditions.append("archived = ?")
        values.append(int(archived))

    query = "SELECT * FROM routes"
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY creation_date DESC, route_id DESC"
    if limit is not None and not fuzzy:
        query += " LIMIT ?"
        values.append(int(limit))

    cursor = conn.cursor()
    routes = [format_table(row) for row in cursor.execute(query, values).fetchall()]

    if fuzzy and (author or name):
        author_query = _normalize_text(author) if author else None
        name_query = _normalize_text(name) if name else None
        scored: list[tuple[float, dict]] = []
        for route in routes:
            scores = []
            if author_query:
                scores.append(
                    _fuzzy_score(
                        author_query, _normalize_text(str(route.get("author") or ""))
                    )
                )
            if name_query:
                scores.append(
                    _fuzzy_score(
                        name_query,
                        _normalize_text(str(route.get("route_name") or "")),
                    )
                )
            score = min(scores)
            if score >= FUZZY_THRESHOLD:
                scored.append((score, route))
        scored.sort(key=lambda item: (-item[0], -(item[1].get("route_id") or 0)))
        routes = [route for _, route in scored]

    if fuzzy and limit is not None:
        routes = routes[: int(limit)]
    return routes


def get_route(conn: libsql.Connection, route_id: int) -> dict | None:
    """Restituisce una route per ID, oppure None se non esiste."""

    cursor = conn.cursor()
    route = cursor.execute(
        "SELECT * FROM routes WHERE route_id = ?", (route_id,)
    ).fetchone()
    return format_table(route) if route else None


def has_image_url(conn: libsql.Connection, image_url: str) -> bool:
    """Indica se l'immagine è già usata da una route finalizzata."""

    if not image_url:
        return False
    cursor = conn.cursor()
    row = cursor.execute(
        "SELECT 1 FROM routes WHERE image_url = ? LIMIT 1", (image_url,)
    ).fetchone()
    return row is not None


def get_routes_from_author(conn: libsql.Connection, author: str) -> list[dict]:
    """Restituisce tutte le route create da un autore."""

    if not author:
        return []
    return search_routes(conn, author=author)


def get_parts(conn: libsql.Connection, route_id: int) -> list[dict]:
    """Restituisce le foto aggiuntive di un blocco, in ordine di creazione."""

    rows = conn.cursor().execute(
        "SELECT * FROM routes WHERE parent_route_id = ? ORDER BY route_id",
        (route_id,),
    ).fetchall()
    return [format_table(row) for row in rows]


def get_parts_counts(
    conn: libsql.Connection, route_ids: list[int]
) -> dict[int, int]:
    """Conta le foto aggiuntive di ogni blocco richiesto."""

    ids = [int(route_id) for route_id in route_ids]
    if not ids:
        return {}
    placeholders = ", ".join("?" for _ in ids)
    rows = conn.cursor().execute(
        "SELECT parent_route_id, COUNT(*) FROM routes "
        f"WHERE parent_route_id IN ({placeholders}) GROUP BY parent_route_id",
        ids,
    ).fetchall()
    return {int(row[0]): int(row[1]) for row in rows}


### SETS


def edit_route(
    conn: libsql.Connection, route_id: int, data_to_override: dict
) -> None:
    """Aggiorna solo le colonne ammesse di una route."""

    if not data_to_override:
        raise ValueError("Nessun dato da aggiornare")
    invalid = set(data_to_override) - EDITABLE_FIELDS
    if invalid:
        raise ValueError(f"Campi non aggiornabili: {', '.join(sorted(invalid))}")
    instruction = ", ".join(f"{key} = ?" for key in data_to_override)
    values = [*data_to_override.values(), route_id]
    with atomic(conn) as cursor:
        cursor.execute(f"UPDATE routes SET {instruction} WHERE route_id = ?", values)


def add_route(
    conn: libsql.Connection,
    route_data: dict,
    holds_data: list,
    parent_route_id: int | None = None,
) -> int:
    """Inserisce una route e le sue prese in un'unica transazione.

    Con ``parent_route_id`` la route è una foto aggiuntiva di un blocco
    esistente e non compare nei feed né assegna punti.
    """

    name = route_data.get("route_name")
    author = route_data.get("author")
    image_url = route_data.get("image_url")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Nome della via obbligatorio")
    if not isinstance(author, str) or not author.strip():
        raise ValueError("Autore obbligatorio")
    if not isinstance(image_url, str) or not image_url:
        raise ValueError("Immagine della via obbligatoria")
    if not isinstance(holds_data, list):
        raise ValueError("Prese non valide")
    if parent_route_id is not None:
        parent = get_route(conn, parent_route_id)
        if parent is None or parent.get("parent_route_id") is not None:
            raise ValueError("Blocco di appartenenza non valido")

    with atomic(conn) as cursor:
        cursor.execute(
            "INSERT INTO routes(route_name, author, creation_date, route_grade, "
            "route_description, image_url, parent_route_id) VALUES (?,?,?,?,?,?,?)",
            (
                name.strip(),
                author.strip(),
                _today(),
                route_data.get("route_grade") or None,
                route_data.get("route_description") or "",
                image_url,
                parent_route_id,
            ),
        )
        route_id = cursor.lastrowid
        sql_holds.insert_holds(cursor, route_id, holds_data)
    return route_id


### DELETES


def del_route(conn: libsql.Connection, route_id: int) -> None:
    """Cancella route, prese e bete in un'unica transazione.

    Se la route è un blocco, elimina anche tutte le sue foto aggiuntive.
    La rimozione delle immagini è responsabilità del chiamante e va fatta solo
    dopo il successo di questa funzione.
    """

    with atomic(conn) as cursor:
        children = cursor.execute(
            "SELECT route_id FROM routes WHERE parent_route_id = ?", (route_id,)
        ).fetchall()
        route_ids = [route_id, *[int(row[0]) for row in children]]
        placeholders = ", ".join("?" for _ in route_ids)
        cursor.execute(
            f"DELETE FROM betas WHERE route_id IN ({placeholders})", route_ids
        )
        cursor.execute(
            f"DELETE FROM holds WHERE route_id IN ({placeholders})", route_ids
        )
        cursor.execute(
            f"DELETE FROM routes WHERE route_id IN ({placeholders})", route_ids
        )


### INIT


def init_routes_table(conn: libsql.Connection) -> None:
    """Crea la tabella route se non esiste già."""

    conn.cursor().execute(
        """CREATE TABLE IF NOT EXISTS routes(
        route_id INTEGER PRIMARY KEY AUTOINCREMENT,
        route_name TEXT,
        author TEXT,
        creation_date TEXT,
        route_grade TEXT,
        route_description TEXT,
        image_url TEXT,
        archived INTEGER NOT NULL DEFAULT 0,
        parent_route_id INTEGER,
        FOREIGN KEY (author) REFERENCES users(user_name)
    )"""
    )
    conn.commit()
