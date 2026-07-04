from pathlib import Path

from app.db.connection import get_rw_connection, resolve_db_path

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def migrate() -> None:
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = get_rw_connection()
    conn.executescript(schema_sql)
    conn.commit()
    print(f"Migrated schema at {resolve_db_path()}")


if __name__ == "__main__":
    migrate()
