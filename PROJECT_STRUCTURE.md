# Project Structure

Kept up to date as files are added/moved, so a new session can orient without
re-exploring the whole repo. `server/` is a standalone Python project (its
own venv, not an npm workspace); `client/` is an npm-managed React app at the
repo root's `workspaces`.

```
DBQueryNaturalLanguage/
├── package.json              # npm workspaces root (client only); dev/build scripts
├── .gitignore
├── LICENSE                    # MIT
├── README.md                 # overview, setup, safety model, testing, CI, contributing
├── PROJECT_STRUCTURE.md      # this file
├── TODO.md                   # build phase checklist
├── .github/
│   └── workflows/
│       └── ci.yml             # backend (ruff + pytest) and frontend (tsc + vitest + build) CI jobs

├── server/                   # Python + FastAPI API
│   ├── requirements.txt        # runtime dependencies only
│   ├── requirements-dev.txt     # + pytest, pytest-cov, ruff, httpx (for TestClient)
│   ├── pyproject.toml            # ruff + pytest + coverage config
│   ├── .env.example          # documents required env vars (copy to .env)
│   ├── README.md              # backend-specific setup, layout, safety model, testing, implementation notes
│   ├── data/                  # gitignored; app.db created by migrate/seed
│   ├── app/
│   │   ├── main.py             # app factory + lifespan (boot checks deferred to startup, not import time — testable)
│   │   ├── config.py            # pydantic-settings env accessor; require_openai_key()
│   │   ├── schemas.py            # API contract models — camelCase aliases so JSON matches client/src/types/apiTypes.ts
│   │   ├── db/
│   │   │   ├── schema.sql               # DDL for categories/customers/products/orders/order_items
│   │   │   ├── connection.py             # rw + readonly sqlite3 connections (readonly via `mode=ro` URI)
│   │   │   ├── migrate.py                # applies schema.sql (idempotent)
│   │   │   ├── seed.py                    # deterministic seed data (Faker, seed=42), order dates relative to `now`
│   │   │   └── schema_introspection.py     # PRAGMA-based introspection -> SchemaDescription (cached at boot)
│   │   ├── llm/
│   │   │   ├── openai_client.py
│   │   │   ├── prompt_builder.py           # system prompt + schema context + few-shot examples + clarification history
│   │   │   ├── nl_to_sql.py                 # generate_sql(): calls OpenAI via Structured Outputs, returns typed status
│   │   │   └── types.py                      # GenerateSqlModelOutput (Pydantic), PreviousAttempt
│   │   ├── validation/
│   │   │   ├── sql_validator.py             # sqlglot AST validation: SELECT-only, allowlists, LIMIT injection — the core safety boundary
│   │   │   ├── allowed_schema.py             # pure allowlist helpers from a SchemaDescription (no DB import, safe for unit tests)
│   │   │   ├── live_allowed_schema.py         # allowed_schema_from_live_db() — wires allowed_schema.py to the live DB
│   │   │   └── errors.py                       # SqlSyntaxError, SqlSemanticError, ForbiddenStatementError, QueryExecutionError, LlmError
│   │   ├── query/
│   │   │   └── query_executor.py             # runs validated SQL on the read-only connection, LIMIT+1 truncation detection
│   │   ├── routes/
│   │   │   ├── query_routes.py                # POST /api/query/generate, /execute, /retry
│   │   │   ├── schema_routes.py                 # GET /api/schema
│   │   │   └── health_routes.py                   # GET /api/health
│   │   └── middleware/
│   │       ├── rate_limiter.py                  # in-memory per-IP fixed-window limiter (bounds OpenAI cost)
│   │       └── error_handlers.py                  # exception -> {"error": {...}} JSON mapping
│   └── tests/                                   # 69 tests total; see server/README.md's Testing section
│       ├── conftest.py                            # temp_db_env / seeded_db / client fixtures — full DB isolation per test
│       ├── test_schemas.py                         # camelCase serialization contract
│       ├── db/
│       │   ├── test_schema_introspection.py
│       │   └── test_seed.py
│       ├── validation/
│       │   ├── test_sql_validator.py                # the core safety-boundary tests
│       │   └── test_allowed_schema.py
│       ├── llm/
│       │   ├── test_prompt_builder.py
│       │   └── test_nl_to_sql.py                     # mocked-OpenAI-client orchestration + error handling
│       └── routes/
│           └── test_query_routes.py                   # generate/execute/retry, mocked LLM, real validator + temp DB

├── client/                   # React + Vite UI
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts        # dev server (proxies /api -> :4000) + Vitest config (jsdom, coverage)
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx               # chat layout: left sidebar (history+schema), scrollable chat feed, persistent bottom composer
│       ├── test/
│       │   └── setup.ts           # jest-dom matchers + automatic RTL cleanup between tests
│       ├── types/
│       │   └── apiTypes.ts        # API contract types (GenerateRequest/Response, ExecuteRequest/Response, SchemaDescription, etc.) — mirrors server/app/schemas.py
│       ├── api/
│       │   └── queryApi.ts        # fetch wrappers: generateSql(), executeSql(), retrySql(), getSchema(); ApiError + ValidationFailedOutcome types
│       ├── hooks/
│       │   ├── useQueryFlow.ts     # turn-based conversation model: turns: ConversationTurn[], each with its own TurnState (generating/clarifying/proposalReady/proposalInvalid/executing/result/executionFailed/generateFailed)
│       │   └── useQueryFlow.test.ts # 12 tests covering the full state machine, mocked API
│       ├── components/
│       │   ├── ChatTurn.tsx              # renders one full turn: user question bubble, any clarification exchanges, assistant response (SqlPreview/ResultsTable/ErrorBanner per phase)
│       │   ├── QuestionInput.tsx           # NL textarea + example chips (always visible) + Generate button — the default composer
│       │   ├── QuestionInput.test.tsx
│       │   ├── ClarificationPrompt.tsx      # answer box shown as the composer when the last turn is awaiting clarification
│       │   ├── SqlPreview.tsx                # generated SQL (editable) + explanation/assumptions/warnings + Run button
│       │   ├── SqlPreview.test.tsx
│       │   ├── ResultsTable.tsx               # generic {columns, rows} table renderer, incl. empty-state and single-value stat callout
│       │   ├── ResultsTable.test.tsx
│       │   ├── ErrorBanner.tsx                 # LLM/validation/execution error display + Ask AI to fix / Edit SQL
│       │   ├── ErrorBanner.test.tsx
│       │   ├── HistoryPanel.tsx                 # left-sidebar list of turns; click scrolls the chat feed to that turn (id="turn-{id}")
│       │   ├── DebugPanel.tsx                    # collapsible: raw system prompt/schema context/model JSON/validation warnings, nested per-turn
│       │   └── SchemaExplorer.tsx                 # renders GET /api/schema for reference
│       └── styles/
│           └── index.css          # plain CSS, dark/light via prefers-color-scheme; chat-layout/chat-bubble/chat-feed/chat-composer rules
```

Test files are colocated next to the source they test (`Component.test.tsx`
beside `Component.tsx`) per common React/Vitest convention, in contrast to the
backend's separate mirrored `tests/` package (the more common pytest
convention). Both approaches are deliberate, matching each ecosystem's norms.

## History / notable decisions

- **Originally two backends.** The project started as a Node.js + Express +
  TypeScript backend (with a `shared/` npm workspace package for types used
  by both server and client), fully built and verified end-to-end with a real
  OpenAI key. It was then ported line-for-line to Python + FastAPI in a
  `server-py/` folder — identical REST contract, verified against the same
  unmodified React frontend. Once the Python port was confirmed working, the
  Node backend and `shared/` package were removed, `server-py/` was renamed
  to `server/`, and the API types that used to live in `shared/` were copied
  into `client/src/types/apiTypes.ts` (the client is the only remaining
  TypeScript consumer, so a separate shared package added workspace overhead
  without benefit).
- **Database driver**: `sqlite3` (Python stdlib) with a genuinely read-only
  connection opened via a `mode=ro` URI — no native module/build tooling
  required. (The original Node version hit the same "avoid a native
  dependency" consideration and landed on `node:sqlite`.)
- **SQL validation**: `sqlglot`, an AST-based SQL parser/transpiler.
  Table-qualified column checks resolve aliases back to real table names
  explicitly (`c` → `customers`), since `column.table` returns the alias as
  written. CTE-defined names are excluded from the table allowlist check.
- **LIMIT+1 truncation probe**: the validator requests one more row than it
  intends to show, so the executor can tell "exactly N rows exist" apart from
  "there were more, truncated" — this was fixed after an early version's
  `truncated` flag only tripped past the hard max (500), silently hiding
  truncation at the more common default limit (200).
- **`main.py` uses a FastAPI `lifespan` context manager**, not module-level
  boot code. Originally `require_openai_key()`/`migrate()` ran at import time,
  which meant importing `app.main` for tests required a real-looking API key
  and touched the real dev database. Moving those checks into `lifespan`
  keeps `create_app()` side-effect-free until an app instance actually starts
  (including under `TestClient(app)` as a context manager), which is what
  makes the route test suite possible without a live server or real key.
