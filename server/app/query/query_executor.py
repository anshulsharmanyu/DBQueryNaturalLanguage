import time

from app.db.connection import get_readonly_connection
from app.schemas import ExecuteResponse
from app.validation.errors import QueryExecutionError


def execute_read_only_query(sql: str, effective_limit: int) -> ExecuteResponse:
    """
    Runs already-validated SQL against a dedicated read-only connection — a
    backstop that holds even if the AST validator has a bug, since writes are
    rejected at the driver level on a read-only handle.

    `effective_limit` is the row count the caller intends to show; the SQL
    itself is expected to have been validated with a LIMIT of
    effective_limit + 1 (see sql_validator.py), so we can tell "exactly
    effective_limit rows exist" apart from "there were more, truncated".
    """
    conn = get_readonly_connection()
    start = time.perf_counter()

    try:
        cursor = conn.execute(sql)
        rows = [dict(row) for row in cursor.fetchall()]
    except Exception as err:
        raise QueryExecutionError(str(err)) from err

    execution_time_ms = round((time.perf_counter() - start) * 1000)
    truncated = len(rows) > effective_limit
    limited_rows = rows[:effective_limit] if truncated else rows
    columns = list(limited_rows[0].keys()) if limited_rows else []

    return ExecuteResponse(
        columns=columns,
        rows=limited_rows,
        row_count=len(limited_rows),
        truncated=truncated,
        execution_time_ms=execution_time_ms,
    )
