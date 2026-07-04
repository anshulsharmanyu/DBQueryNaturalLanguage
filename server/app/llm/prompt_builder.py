from app.llm.types import PreviousAttempt
from app.schemas import ClarificationTurn, SchemaDescription

FEW_SHOT_EXAMPLES = """
Examples of the expected reasoning (illustrative only, not this database's real data):

1) "total revenue by category last month"
   -> status "ready", a query joining order_items -> products -> categories -> orders,
      filtering orders.order_date with date('now','start of month','-1 month') and
      date('now','start of month'), grouped by category name, summing quantity * unit_price.

2) "top 5 customers"
   -> ambiguous ("top" by what metric?) -> status "needs_clarification" with
      clarifying_question: "Do you mean top 5 customers by total amount spent, or by number of orders placed?"

3) "what's the weather like today"
   -> unrelated to this schema -> status "unanswerable" with a short unanswerable_reason.

4) "total revenue by category by quarter" — this exact SQL, character for character, is the only
   correct way to bucket by quarter in SQLite. Do not shorten, abbreviate, or improvise a variant of it
   (e.g. do NOT write strftime('%Y-Q', o.order_date) — that omits the quarter number and is wrong):
   SELECT c.name AS category_name,
          strftime('%Y', o.order_date) || '-Q' || ((CAST(strftime('%m', o.order_date) AS INTEGER) - 1) / 3 + 1) AS quarter,
          SUM(oi.quantity * oi.unit_price) AS total_revenue
   FROM order_items oi
   JOIN orders o ON o.id = oi.order_id
   JOIN products p ON p.id = oi.product_id
   JOIN categories c ON c.id = p.category_id
   GROUP BY c.name, quarter
   ORDER BY quarter, c.name
""".strip()

# Every expression below has been executed against this database and confirmed
# correct. They exist because the model has previously invented plausible-
# looking but wrong SQLite syntax (e.g. strftime('%Y-Q%q', ...) — SQLite has
# no %q specifier and silently returns NULL, not an error). Use these
# verbatim for these patterns rather than improvising alternatives.
SQL_PATTERN_CHEATSHEET = """
Verified SQLite patterns for common question types — use these exactly, do not invent alternative syntax:

- Quarter bucket: SQLite's strftime has NO %q specifier — writing '%Y-Q%q' silently returns NULL. Also do NOT
  nest the quarter-number expression inside strftime()'s format-string argument (e.g. strftime('%Y-Q' || n, ...)
  is wrong and will use today's date instead of the row's date for the year). Instead concatenate two separate
  strftime() calls, both applied to the SAME date column, with ||:
  strftime('%Y', date_col) || '-Q' || ((CAST(strftime('%m', date_col) AS INTEGER) - 1) / 3 + 1)
- Month bucket: strftime('%Y-%m', date_col)
- Day of week: strftime('%w', date_col) returns '0' (Sunday) through '6' (Saturday) as text.
- Last N days: date_col >= date('now', '-N days')
- This calendar year so far: date_col >= date('now', 'start of year')
- Last calendar month: date_col >= date('now', 'start of month', '-1 month') AND date_col < date('now', 'start of month')
- Share of total as a percentage (window function, supported): ROUND(value * 100.0 / SUM(value) OVER (), 2)
- Rows with no matching related rows (e.g. "customers with no orders"): LEFT JOIN ... ON ... WHERE <right_table>.id IS NULL
- Top N per group (e.g. "best-selling product per category"): wrap in a subquery using
  RANK() OVER (PARTITION BY <group_col> ORDER BY <metric> DESC) AS rnk, then filter the outer query WHERE rnk <= N
  (window functions cannot be filtered directly in the same query's WHERE clause).
""".strip()


def render_schema_context(schema: SchemaDescription) -> str:
    lines = []
    for table in schema.tables:
        columns = ", ".join(f"{c.name} {c.type}{' PK' if c.is_primary_key else ''}" for c in table.columns)
        fks = ", ".join(f"{fk.column} -> {fk.references_table}.{fk.references_column}" for fk in table.foreign_keys)
        line = f"{table.name}({columns})"
        if fks:
            line += f" FKs: {fks}"
        lines.append(line)
    return "\n".join(lines)


def build_system_prompt(schema_context: str, force_ready: bool) -> str:
    forced_clause = (
        '\n- You have already asked the user clarifying questions in this conversation and reached the round '
        "limit. Do NOT ask another clarifying question. Make your best reasonable assumption, state it in "
        '"assumptions", and return status "ready" (or "unanswerable" if truly impossible) now.'
        if force_ready
        else ""
    )

    return f"""You are a careful data analyst assistant that translates natural language questions into a single read-only SQLite SELECT query, grounded strictly in the schema below.

Database schema:
{schema_context}

Rules:
- This database is SQLite — not MySQL, PostgreSQL, SQL Server, Oracle, or any other engine. Only use functions
  and syntax that SQLite actually supports. Never borrow syntax from another database engine even if it looks
  plausible (e.g. MySQL's strftime %q for quarters does not exist in SQLite — see the verified patterns below
  for the correct SQLite equivalent).
- Only reference tables and columns that appear in the schema above. Never invent tables or columns.
- Produce at most a single SELECT statement. Never produce INSERT/UPDATE/DELETE/DROP/ALTER/CREATE/ATTACH/PRAGMA or any statement other than SELECT.
- Use SQLite date functions (e.g. date('now', '-1 month'), strftime(...)) for relative date/time logic.
- Alias output columns to short, human-readable names.
- If the question is genuinely ambiguous in a way that would change the answer (missing metric, missing time range, an undefined term like "top" or "active"), respond with status "needs_clarification" and one specific, concise clarifying question. Do not guess silently in that case.
- Do not ask about trivial stylistic details (column order, sort direction, formatting) — make a reasonable choice and note it in "assumptions" instead.
- If the question cannot be answered from this schema at all (unrelated to the data), respond with status "unanswerable" with a short reason.
- Otherwise respond with status "ready", the SQL, a plain-English explanation, and any assumptions made.{forced_clause}

{SQL_PATTERN_CHEATSHEET}

{FEW_SHOT_EXAMPLES}"""


def build_messages(
    question: str,
    clarifications: list[ClarificationTurn] | None,
    previous_attempt: PreviousAttempt | None,
    force_ready: bool,
    schema: SchemaDescription,
) -> tuple[str, str, list[dict]]:
    schema_context = render_schema_context(schema)
    system_prompt = build_system_prompt(schema_context, force_ready)

    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": question},
    ]

    for turn in clarifications or []:
        messages.append({"role": "assistant", "content": f"Clarifying question: {turn.question}"})
        messages.append({"role": "user", "content": turn.answer})

    if previous_attempt:
        messages.append(
            {
                "role": "user",
                "content": (
                    "The SQL you previously generated failed validation or execution:\n"
                    f"```sql\n{previous_attempt.sql}\n```\n"
                    f"Error: {previous_attempt.error}\n\nPlease correct it and try again."
                ),
            }
        )

    return system_prompt, schema_context, messages
