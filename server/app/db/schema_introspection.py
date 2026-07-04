from app.db.connection import get_rw_connection
from app.schemas import SchemaColumn, SchemaDescription, SchemaForeignKey, SchemaTable

_cached: SchemaDescription | None = None


def _list_user_tables() -> list[str]:
    conn = get_rw_connection()
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    return sorted(row["name"] for row in rows)


def get_schema_description(force_refresh: bool = False) -> SchemaDescription:
    """
    Introspects the live database via PRAGMA rather than trusting schema.sql,
    so the LLM prompt and the SQL validator's allowlist can never drift from
    what's actually in the database. Table names come from sqlite_master, not
    user input, so string interpolation into the PRAGMA statement is safe.
    """
    global _cached
    if _cached is not None and not force_refresh:
        return _cached

    conn = get_rw_connection()
    tables: list[SchemaTable] = []
    for table_name in _list_user_tables():
        column_rows = conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
        fk_rows = conn.execute(f'PRAGMA foreign_key_list("{table_name}")').fetchall()

        columns = [
            SchemaColumn(
                name=row["name"],
                type=row["type"],
                nullable=row["notnull"] == 0,
                is_primary_key=row["pk"] > 0,
            )
            for row in column_rows
        ]
        foreign_keys = [
            SchemaForeignKey(
                column=row["from"],
                references_table=row["table"],
                references_column=row["to"],
            )
            for row in fk_rows
        ]
        tables.append(SchemaTable(name=table_name, columns=columns, foreign_keys=foreign_keys))

    _cached = SchemaDescription(tables=tables)
    return _cached


def invalidate_schema_cache() -> None:
    global _cached
    _cached = None
