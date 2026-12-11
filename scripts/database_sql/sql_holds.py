"""Accesso alla tabella holds."""

from __future__ import annotations

import json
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
    "right",
    "left",
}
MAX_ORDER_NUMBER = 999
TABLE_STRUCTURE = (
    "hold_id",
    "route_id",
    "x",
    "y",
    "size",
    "progression_id",
    "constraint_id",
    "order_numbers",
)


def _normalize_order_numbers(value: object) -> list[int]:
    """Normalizza i numeri d'ordine di una presa in una lista di interi.

    Accetta una lista già decodificata oppure una stringa JSON. I numeri
    duplicati vengono rimossi e la lista restituita è ordinata.
    """

    if value is None or value == "":
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError("Ordine della presa non valido") from exc
    if not isinstance(value, list):
        raise ValueError("Ordine della presa non valido")

    numbers: set[int] = set()
    for item in value:
        if isinstance(item, bool):
            raise ValueError("Ordine della presa non valido")
        if isinstance(item, float) and not item.is_integer():
            raise ValueError("Ordine della presa non valido")
        try:
            number = int(item)
        except (TypeError, ValueError) as exc:
            raise ValueError("Ordine della presa non valido") from exc
        if not 1 <= number <= MAX_ORDER_NUMBER:
            raise ValueError("Numero d'ordine fuori intervallo")
        numbers.add(number)
    return sorted(numbers)


def format_table(hold_object: tuple) -> dict:
    """Converte una riga del database in dizionario."""

    hold = {
        column: hold_object[index]
        for index, column in enumerate(TABLE_STRUCTURE)
        if index < len(hold_object)
    }
    try:
        hold["order_numbers"] = _normalize_order_numbers(hold.get("order_numbers"))
    except ValueError:
        # Un valore corrotto nel database non deve rendere inutilizzabile la via.
        hold["order_numbers"] = []
    return hold


def validate_holds(holds_data: list, *, allow_order: bool = False) -> list[dict]:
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
                # I numeri si possono impostare solo dopo la creazione.
                "order_numbers": (
                    _normalize_order_numbers(hold.get("order_numbers"))
                    if allow_order
                    else []
                ),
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


def block_ids_with_order(
    conn: libsql.Connection, route_ids: list[int] | None = None
) -> set[int]:
    """Restituisce gli ID dei blocchi con almeno un numero d'ordine.

    Le prese delle foto aggiuntive appartengono al blocco padre: il risultato
    contiene sempre l'ID del blocco, mai quello di una singola parte.
    """

    query = (
        "SELECT DISTINCT COALESCE(r.parent_route_id, r.route_id) "
        "FROM holds h JOIN routes r ON r.route_id = h.route_id "
        "WHERE h.order_numbers IS NOT NULL "
        "AND h.order_numbers <> '' AND h.order_numbers <> '[]'"
    )
    values: list[int] = []
    if route_ids is not None:
        values = [int(route_id) for route_id in route_ids]
        if not values:
            return set()
        placeholders = ", ".join("?" for _ in values)
        query += (
            f" AND COALESCE(r.parent_route_id, r.route_id) IN ({placeholders})"
        )
    rows = conn.cursor().execute(query, values).fetchall()
    return {int(row[0]) for row in rows if row[0] is not None}


### SETS


def insert_holds(
    cursor: libsql.Cursor,
    route_id: int,
    holds_data: list,
    *,
    allow_order: bool = False,
) -> None:
    """Inserisce le prese utilizzando il cursor di una transazione in corso."""

    for hold in validate_holds(holds_data, allow_order=allow_order):
        cursor.execute(
            "INSERT INTO holds (route_id, x, y, size, progression_id, "
            "constraint_id, order_numbers) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                route_id,
                hold["x"],
                hold["y"],
                hold["size"],
                hold["progression_id"],
                hold["constraint_id"],
                json.dumps(hold["order_numbers"]),
            ),
        )


def add_holds(
    conn: libsql.Connection,
    route_id: int,
    holds_data: list,
    *,
    allow_order: bool = False,
) -> None:
    """Aggiunge prese a una route in un'unica transazione."""

    with atomic(conn) as cursor:
        insert_holds(cursor, route_id, holds_data, allow_order=allow_order)


def edit_holds(conn: libsql.Connection, route_id: int, holds_data: list) -> None:
    """Sostituisce le prese in modo atomico: non resta mai una route vuota."""

    validated = validate_holds(holds_data, allow_order=True)
    with atomic(conn) as cursor:
        cursor.execute("DELETE FROM holds WHERE route_id = ?", (route_id,))
        insert_holds(cursor, route_id, validated, allow_order=True)


def set_order_numbers(
    conn: libsql.Connection, route_ids: list[int], assignments: list
) -> None:
    """Aggiorna i numeri d'ordine delle prese di un blocco e delle sue parti.

    ``assignments`` è una lista di dizionari ``{"hold_id": int,
    "order_numbers": list[int]}``. Ogni numero può comparire una sola volta
    nel blocco, mentre una stessa presa può avere più numeri.
    """

    if not isinstance(route_ids, list) or not route_ids:
        raise ValueError("Blocco non valido")
    try:
        allowed_routes = [int(route_id) for route_id in route_ids]
    except (TypeError, ValueError) as exc:
        raise ValueError("Blocco non valido") from exc
    if not isinstance(assignments, list):
        raise ValueError("Ordine delle prese non valido")

    with atomic(conn) as cursor:
        placeholders = ", ".join("?" for _ in allowed_routes)
        rows = cursor.execute(
            f"SELECT hold_id FROM holds WHERE route_id IN ({placeholders})",
            allowed_routes,
        ).fetchall()
        valid_ids = {int(row[0]) for row in rows}

        parsed: dict[int, list[int]] = {}
        used_numbers: dict[int, int] = {}
        for item in assignments:
            if not isinstance(item, dict):
                raise ValueError("Ordine delle prese non valido")
            try:
                hold_id = int(item.get("hold_id"))
            except (TypeError, ValueError) as exc:
                raise ValueError("Presa non valida") from exc
            if hold_id not in valid_ids:
                raise ValueError("Presa non appartenente al blocco")
            numbers = _normalize_order_numbers(item.get("order_numbers"))
            for number in numbers:
                owner = used_numbers.get(number)
                if owner is not None and owner != hold_id:
                    raise ValueError(
                        f"Il numero {number} è già assegnato a un'altra presa"
                    )
                used_numbers[number] = hold_id
            parsed[hold_id] = numbers

        for hold_id, numbers in parsed.items():
            cursor.execute(
                f"UPDATE holds SET order_numbers = ? WHERE hold_id = ? "
                f"AND route_id IN ({placeholders})",
                [json.dumps(numbers), hold_id, *allowed_routes],
            )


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
        order_numbers TEXT,
        FOREIGN KEY (route_id) REFERENCES routes(route_id) ON DELETE CASCADE
    )"""


def init_holds_table(conn: libsql.Connection) -> None:
    """Crea la tabella prese se non esiste già."""

    conn.cursor().execute(create_table_sql())
    conn.commit()
