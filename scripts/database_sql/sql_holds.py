"""Accesso alla tabella holds."""

from __future__ import annotations

import libsql
import math

from scripts.database_sql.transaction import atomic

PROGRESSION_IDS = {"start", "middle", "zone", "top"}
CONSTRAINT_IDS = {
    "normal",
    "foot",
    "only_hand",
    "only_foot",
    "only_volume",
    "no_volume",
}
TABLE_STRUCTURE = (
    "hold_id",
    "route_id",
    "x",
    "y",
    "size",
    "progression_id",
    "constraint_id",
)


def format_table(hold_object: tuple) -> dict:
    """Converte una riga del database in dizionario."""

    return {
        column: hold_object[index]
        for index, column in enumerate(TABLE_STRUCTURE)
        if index < len(hold_object)
    }


def validate_holds(holds_data: list) -> list[dict]:
    """Normalizza e valida le prese ricevute dal client."""

    if not isinstance(holds_data, list):
        raise ValueError("Le prese devono essere una lista")
    validated: list[dict] = []
    for hold in holds_data:
        if not isinstance(hold, dict):
            raise ValueError("Presa non valida")
        try:
            x = float(hold["x"])
            y = float(hold["y"])
            size = float(hold["size"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Coordinate o dimensione della presa non valide") from exc
        if not all(math.isfinite(value) for value in (x, y, size)):
            raise ValueError("Coordinate o dimensione della presa non valide")
        if not (-0.01 <= x <= 1.01) or not (-0.01 <= y <= 1.01):
            raise ValueError("Coordinate della presa fuori intervallo")
        if not 0.1 <= size <= 12:
            raise ValueError("Dimensione della presa non valida")
        progression = hold.get("progression_id", "middle")
        constraint = hold.get("constraint_id", "normal")
        if not isinstance(progression, str) or progression not in PROGRESSION_IDS:
            raise ValueError("Tipo di presa non valido")
        if not isinstance(constraint, str) or constraint not in CONSTRAINT_IDS:
            raise ValueError("Utilizzo della presa non valido")
        validated.append(
            {
                "x": x,
                "y": y,
                "size": size,
                "progression_id": progression,
                "constraint_id": constraint,
            }
        )
    return validated


### GETS


def get_holds(conn: libsql.Connection, route_id: int) -> list[dict]:
    """Restituisce le prese di una route, ordinate per ID."""

    holds = conn.cursor().execute(
        "SELECT * FROM holds WHERE route_id = ? ORDER BY hold_id", (route_id,)
    ).fetchall()
    return [format_table(hold) for hold in holds]


### SETS


def insert_holds(cursor: libsql.Cursor, route_id: int, holds_data: list) -> None:
    """Inserisce le prese utilizzando il cursor di una transazione in corso."""

    for hold in validate_holds(holds_data):
        cursor.execute(
            "INSERT INTO holds (route_id, x, y, size, progression_id, constraint_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                route_id,
                hold["x"],
                hold["y"],
                hold["size"],
                hold["progression_id"],
                hold["constraint_id"],
            ),
        )


def add_holds(conn: libsql.Connection, route_id: int, holds_data: list) -> None:
    """Aggiunge prese a una route in un'unica transazione."""

    with atomic(conn) as cursor:
        insert_holds(cursor, route_id, holds_data)


def edit_holds(conn: libsql.Connection, route_id: int, holds_data: list) -> None:
    """Sostituisce le prese in modo atomico: non resta mai una route vuota."""

    validated = validate_holds(holds_data)
    with atomic(conn) as cursor:
        cursor.execute("DELETE FROM holds WHERE route_id = ?", (route_id,))
        insert_holds(cursor, route_id, validated)


### DELETES


def del_holds(conn: libsql.Connection, route_id: int) -> None:
    """Elimina tutte le prese di una route."""

    with atomic(conn) as cursor:
        cursor.execute("DELETE FROM holds WHERE route_id = ?", (route_id,))


### INIT


def create_table_sql(table_name: str = "holds") -> str:
    """DDL della tabella prese, usata anche dalla migrazione delle FK."""

    return f"""CREATE TABLE IF NOT EXISTS {table_name}(
        hold_id INTEGER PRIMARY KEY AUTOINCREMENT,
        route_id INTEGER,
        x REAL,
        y REAL,
        size REAL,
        progression_id TEXT,
        constraint_id TEXT,
        FOREIGN KEY (route_id) REFERENCES routes(route_id) ON DELETE CASCADE
    )"""


def init_holds_table(conn: libsql.Connection) -> None:
    """Crea la tabella prese se non esiste già."""

    conn.cursor().execute(create_table_sql())
    conn.commit()
