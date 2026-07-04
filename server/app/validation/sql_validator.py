from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from app.config import get_settings
from app.validation.allowed_schema import AllowedSchema
from app.validation.errors import ForbiddenStatementError, SqlSemanticError, SqlSyntaxError

DIALECT = "sqlite"


@dataclass
class ValidationResult:
    """
    sql: normalized SQL with LIMIT (effective_limit + 1) baked in — this, not
    the caller's raw string, is what should run. The "+1" lets the executor
    detect whether there were more matching rows than effective_limit, so
    truncation can be reported accurately regardless of whether the limit
    came from the model or from our own default.
    """

    sql: str
    warnings: list[str]
    effective_limit: int


def _is_query_expression(node: exp.Expression) -> bool:
    """True for a SELECT, or a UNION/INTERSECT/EXCEPT composed entirely of query expressions."""
    if isinstance(node, exp.Select):
        return True
    if isinstance(node, exp.SetOperation):
        return _is_query_expression(node.left) and _is_query_expression(node.right)
    return False


def validate_sql(raw_sql: str, allowed_schema: AllowedSchema) -> ValidationResult:
    """
    The core safety boundary for this app: parses SQL into an AST and rejects
    anything that isn't a single, schema-grounded SELECT statement. This is
    what actually defends against a malicious/injected natural-language
    question, regardless of how well the LLM's prompt is worded — the
    model's output is never trusted, only what survives this parser.
    """
    trimmed = raw_sql.strip()
    if not trimmed:
        raise SqlSyntaxError("No SQL was provided.")

    try:
        parsed = sqlglot.parse(trimmed, dialect=DIALECT)
    except ParseError as err:
        raise SqlSyntaxError(str(err)) from err

    # sqlglot represents a bare trailing comment as an extra `Semicolon`
    # placeholder statement; filter those (and Nones) out before counting.
    statements = [s for s in parsed if s is not None and not isinstance(s, exp.Semicolon)]
    if not statements:
        raise SqlSyntaxError("No SQL was provided.")
    if len(statements) > 1:
        raise ForbiddenStatementError(
            "Only a single SQL statement is allowed (found multiple semicolon-separated statements)."
        )
    statement = statements[0]

    if not _is_query_expression(statement):
        raise ForbiddenStatementError(f'Only SELECT statements are allowed (found "{type(statement).__name__}").')

    # CTE-defined names aren't real tables and shouldn't be checked against the schema.
    cte_names = {cte.alias_or_name.lower() for cte in statement.find_all(exp.CTE)}

    # Table allowlist. find_all() walks the whole AST, so this also covers
    # tables referenced only inside subqueries/CTE bodies. Also build an
    # alias -> real table name map (e.g. "c" -> "customers") for resolving
    # column references below.
    unknown_tables: set[str] = set()
    alias_to_table: dict[str, str] = {}
    for table in statement.find_all(exp.Table):
        name = table.name
        if name and name.lower() not in cte_names and not allowed_schema.has_table(name):
            unknown_tables.add(name)
        if name:
            alias_to_table[table.alias_or_name.lower()] = name
    if unknown_tables:
        details = sorted(unknown_tables)
        raise SqlSemanticError(f"Query references unknown table(s): {', '.join(details)}.", details)

    # Column allowlist: hard-fail when a column is confidently attributed to a
    # known table but doesn't exist there; skip when the parser can't
    # attribute the column to one specific table (aggregates, expressions,
    # unqualified columns, `SELECT *`) — fewer false rejections at the cost
    # of not catching every possible typo.
    unknown_columns: list[str] = []
    seen: set[tuple[str, str]] = set()
    for column in statement.find_all(exp.Column):
        qualifier = column.table
        column_name = column.name
        if not qualifier or qualifier.lower() in cte_names:
            continue
        table_name = alias_to_table.get(qualifier.lower(), qualifier)
        key = (table_name.lower(), column_name.lower())
        if key in seen:
            continue
        seen.add(key)
        if not allowed_schema.has_column(table_name, column_name):
            unknown_columns.append(f"{table_name}.{column_name}")
    if unknown_columns:
        raise SqlSemanticError(f"Query references unknown column(s): {', '.join(unknown_columns)}.", unknown_columns)

    settings = get_settings()
    warnings: list[str] = []

    requested_limit = settings.row_limit_default
    existing_limit = statement.args.get("limit")
    if existing_limit is not None:
        try:
            requested_limit = int(existing_limit.expression.this)
        except (AttributeError, TypeError, ValueError):
            requested_limit = settings.row_limit_default

    effective_limit = requested_limit
    if effective_limit > settings.row_limit_max:
        warnings.append(f"Requested LIMIT {effective_limit} exceeds the maximum of {settings.row_limit_max}; clamped.")
        effective_limit = settings.row_limit_max

    # Ask the DB for one extra row so the executor can tell "exactly
    # effective_limit rows exist" apart from "there were more, truncated".
    # sqlglot keeps OFFSET as a separate arg, so replacing `limit` alone
    # preserves any existing OFFSET automatically.
    statement.set("limit", exp.Limit(expression=exp.Literal.number(effective_limit + 1)))

    normalized_sql = statement.sql(dialect=DIALECT)
    return ValidationResult(sql=normalized_sql, warnings=warnings, effective_limit=effective_limit)
