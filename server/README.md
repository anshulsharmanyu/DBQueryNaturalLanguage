# server — Python/FastAPI backend

The API for the NL-to-SQL demo: turns a natural-language question into
validated, read-only SQL against the SQLite database in `data/`, via OpenAI
Structured Outputs.

## Stack

| Layer | Technology |
|---|---|
| Web framework | FastAPI + Uvicorn |
| Database | `sqlite3` (Python stdlib) |
| SQL AST validation | `sqlglot` |
| LLM | `openai` SDK, Structured Outputs (Pydantic `response_format`) |
| Config/validation | Pydantic + `pydantic-settings` |
| Seeding | `Faker` |
| Tests | pytest + pytest-cov (69 tests, ~96% coverage) |
| Lint | ruff |

JSON over the wire uses camelCase (via Pydantic `alias_generator`) to match
what the React client (`../client`) expects; internal Python code uses
idiomatic snake_case.

## Setup

```bash
cd server
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
copy .env.example .env        # then fill in OPENAI_API_KEY
.venv\Scripts\python.exe -m app.db.seed         # migrates + seeds the SQLite database
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 4000
```

(`requirements-dev.txt` includes everything in `requirements.txt` plus test/lint
tooling — use plain `requirements.txt` instead if you only want to run the
server, not develop on it.)

Invoking `.venv\Scripts\python.exe` directly (rather than `activate`-ing
first) avoids two common Windows footguns: PowerShell's script execution
policy blocking `Activate.ps1`, and forgetting to activate and accidentally
running against the system Python (which doesn't have these dependencies —
you'd see `ModuleNotFoundError: No module named 'sqlglot'` or similar).

If you do prefer activating (e.g. on macOS/Linux with
`source .venv/bin/activate`, or PowerShell with `.venv\Scripts\Activate.ps1`
if your execution policy allows it), the commands above work the same
without the `.venv\Scripts\python.exe -m` prefix.

Then, from the repo root in a second terminal: `npm run dev -w client` (or
just `npm run dev`) — it proxies `/api` to `:4000`.

## Scripts

| Command | What it does |
|---|---|
| `uvicorn app.main:app --reload --port 4000` | Runs the dev server |
| `python -m app.db.migrate` | Applies `app/db/schema.sql` |
| `python -m app.db.seed` | Seeds sample data (idempotent; pass `--force` to reseed) |
| `pytest` | Runs the test suite (69 tests) |
| `pytest --cov=app --cov-report=term-missing` | Runs tests with a coverage report |
| `ruff check .` | Lints the codebase |
| `ruff check . --fix` | Lints and auto-fixes what it can |

## Safety model

Generated SQL is never trusted blindly:

- **Prompt layer** (`app/llm/prompt_builder.py`): the model is told the real
  schema (introspected live via `PRAGMA`, never hand-typed) and instructed to
  produce SQLite `SELECT`-only queries.
- **Validation layer** (`app/validation/sql_validator.py`) — the actual
  security boundary: parses SQL into an AST via `sqlglot` and rejects
  anything that isn't a single `SELECT` against known tables/columns,
  regardless of how the natural-language question was worded.
- **Confirmation layer**: the frontend always shows the generated SQL and
  requires an explicit "Run" click — including after any LLM auto-fix retry.
- **Execution layer** (`app/query/query_executor.py`): queries run on a
  connection opened read-only at the SQLite driver level (`mode=ro` URI),
  with a row-limit-plus-one probe so truncated results are always flagged
  rather than silently hidden.

## Layout

```
app/
  main.py                  # app factory: CORS, routers, error handlers, boot checks
  config.py                 # pydantic-settings env accessor; require_openai_key()
  schemas.py                  # API contract models — camelCase aliases
  db/
    schema.sql                 # DDL for categories/customers/products/orders/order_items
    connection.py               # rw + readonly sqlite3 connections
    migrate.py                  # applies schema.sql (idempotent)
    seed.py                      # deterministic seed data (Faker, seed=42)
    schema_introspection.py       # PRAGMA-based introspection, cached at boot
  llm/
    openai_client.py
    prompt_builder.py             # system prompt + schema context + few-shot examples
    nl_to_sql.py                    # generate_sql(): Structured Outputs call
    types.py                          # GenerateSqlModelOutput (Pydantic), PreviousAttempt
  validation/
    sql_validator.py               # the core safety boundary
    allowed_schema.py                # pure allowlist helpers (no DB import)
    live_allowed_schema.py            # wires allowed_schema.py to the live DB
    errors.py                          # SqlSyntaxError, SqlSemanticError, etc.
  query/
    query_executor.py               # runs validated SQL read-only
  routes/
    query_routes.py                  # POST /api/query/generate, /execute, /retry
    schema_routes.py                   # GET /api/schema
    health_routes.py                     # GET /api/health
  middleware/
    rate_limiter.py                    # in-memory per-IP fixed-window limiter
    error_handlers.py                    # exception -> {"error": {...}} JSON mapping
tests/
  conftest.py                            # temp_db_env / seeded_db / client fixtures — full DB isolation per test
  test_schemas.py                         # camelCase serialization contract tests
  db/
    test_schema_introspection.py           # PRAGMA introspection against a temp DB
    test_seed.py                            # row counts, idempotency, date-range correctness
  validation/
    test_sql_validator.py                   # the core safety-boundary tests (18)
    test_allowed_schema.py                   # allowlist case-insensitivity, unknown table/column handling
  llm/
    test_prompt_builder.py                   # system prompt content, message history assembly
    test_nl_to_sql.py                         # mocked-OpenAI-client orchestration + error handling
  routes/
    test_query_routes.py                      # generate/execute/retry, mocked LLM, real validator + temp DB
```

## Testing

The suite runs fully offline — no `OPENAI_API_KEY` or network access needed:

- **DB isolation**: `conftest.py`'s `temp_db_env` fixture points `DB_PATH` at a
  fresh temp SQLite file per test (via `monkeypatch` + resetting the app's
  cached connections/settings), so tests never touch `data/app.db`.
- **LLM isolation**: route and orchestration tests mock `get_openai_client()` /
  `generate_sql()` directly — no real API calls, deterministic responses.
- **`client` fixture**: wraps FastAPI's `TestClient` around a fresh app
  instance per test, triggering the real startup/shutdown lifespan.

## Notable implementation details

- **`sqlglot`** is the AST parser behind validation. Its `exp.Select` /
  `exp.SetOperation` type hierarchy makes "reject anything that isn't
  SELECT" (including UNION/INTERSECT/EXCEPT chains) straightforward.
  Table-qualified column checks resolve aliases back to real table names
  (`c` → `customers`) explicitly, since `column.table` returns the alias as
  written, not the underlying table.
- **LIMIT+1 truncation probe**: the validator bakes in `effective_limit + 1`
  as the actual LIMIT sent to SQLite; `query_executor.py` trims back down and
  sets `truncated` based on whether that extra row came back. This means
  `truncated` is accurate whether the limit came from the model or from our
  own default — a query matching more rows than the limit is never silently
  cut off without the client being told. sqlglot keeps `OFFSET` as a
  separate AST arg, so replacing `limit` alone preserves it automatically.
- **Sync route handlers**: the DB layer (`sqlite3`), SQL validation
  (`sqlglot`), and LLM calls (sync `OpenAI` client) are all synchronous, so
  route functions are plain `def`, not `async def` — FastAPI runs sync path
  operations in a worker thread automatically, avoiding blocking the event
  loop.
