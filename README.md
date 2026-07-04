# DBQueryNaturalLanguage

[![CI](https://github.com/YOUR_USERNAME/DBQueryNaturalLanguage/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/DBQueryNaturalLanguage/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![Node 20](https://img.shields.io/badge/node-20-green)

> Replace `YOUR_USERNAME` above with your actual GitHub username/org once this is pushed, so the CI badge resolves.

A demo project for learning how an LLM can translate natural-language questions
(including aggregations and joins) into SQL against a real multi-table
database — with schema-grounded prompting, AST-based SQL validation, and a
human-in-the-loop confirmation step before anything actually runs.

## How it works

1. You type a question in plain English (e.g. "total revenue by category last month").
2. The backend sends your question, plus the live database schema, to an OpenAI
   model constrained to return structured JSON: either a SQL query + explanation,
   a clarifying question (if the request is ambiguous), or a reason the question
   can't be answered from this schema.
3. If a clarifying question comes back, you answer it and the question is
   regenerated with that context — up to 2 rounds before the model must proceed
   with a stated assumption instead of asking again.
4. Once SQL is proposed, it's validated against the real schema via an AST-based
   parser (`sqlglot`) — only single, read-only `SELECT` statements against known
   tables/columns are allowed, and a row limit is enforced. Nothing runs
   automatically: you review the SQL (and can hand-edit it) and click **Run**.
5. Execution happens on a dedicated **read-only** SQLite connection, as a second
   line of defense on top of the validator.

See [PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md) for the full file layout and
[TODO.md](TODO.md) for build progress.

## Stack

- **Backend**: Python + FastAPI, SQLite (stdlib `sqlite3`), OpenAI API
  (Structured Outputs via Pydantic), `sqlglot` for AST-based SQL validation.
- **Frontend**: React + Vite, chat-style UI.
- **Dummy data**: a small e-commerce database — `categories`, `customers`,
  `products`, `orders`, `order_items`.
- **Testing**: pytest (backend) + Vitest/React Testing Library (frontend), both run in CI on every push/PR.

## Setup

```bash
# 1. Backend
cd server
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
copy .env.example .env        # then fill in OPENAI_API_KEY
.venv\Scripts\python.exe -m app.db.seed         # migrates + seeds the SQLite database
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 4000

# 2. Frontend (separate terminal, from the repo root)
npm install
npm run dev                   # client on :5173, proxies /api to :4000
```

(macOS/Linux: use `.venv/bin/python` instead of `.venv\Scripts\python.exe`, and
`pip install -r requirements-dev.txt` works the same way.)

Then open http://localhost:5173.

## Example questions to try

- "What's the total revenue by category last month?"
- "Who are the top 5 customers by total spend?"
- "What's the average order value per month?"
- "Show me customers who haven't placed an order in the last 90 days." *(ambiguous — expect a clarifying question about what counts as "an order")*
- "What's the weather like today?" *(unanswerable from this schema)*

## Safety model

Generated SQL is never trusted blindly:

- **Prompt layer**: the model is told the real schema and instructed to produce
  SQLite `SELECT`-only queries.
- **Validation layer** (`server/app/validation/sql_validator.py`): parses the
  SQL into an AST and rejects anything that isn't a single `SELECT` against
  known tables/columns — this, not the prompt, is the actual security boundary
  against prompt injection via the natural-language input.
- **Confirmation layer**: the UI always shows the generated SQL and requires an
  explicit "Run" click — including after any LLM auto-fix retry.
- **Execution layer**: queries run on a read-only DB connection with an enforced
  row limit, as a backstop even if the validator has a bug.

See [server/README.md](server/README.md) for backend-specific details
(layout, porting notes, safety model deep-dive).

## Testing

```bash
# Backend — 69 tests (pytest), plus lint
cd server
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
ruff check .
pytest --cov=app --cov-report=term-missing

# Frontend — 31 tests (Vitest + React Testing Library)
npm test -w client
```

Backend tests run against an isolated temp SQLite database per test (never the
real dev database) and mock all OpenAI calls, so the full suite runs offline
with no API key required. Route tests use FastAPI's `TestClient`; the SQL
validator, prompt builder, and LLM orchestration logic each have dedicated
unit tests. Frontend tests cover the conversation state machine
(`useQueryFlow`) and the interactive components (SQL editing, error handling,
example-question chips).

## CI/CD

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and
pull request targeting `main`:

- **Backend job**: installs dependencies, lints with `ruff`, runs the pytest
  suite with coverage.
- **Frontend job**: installs dependencies, typechecks with `tsc`, runs the
  Vitest suite, and builds the production bundle.

Both jobs must pass before a PR can merge (once you enable branch protection
on `main` in the repo settings — see below).

## Contributing / branch workflow

This repo follows a simple [GitHub Flow](https://docs.github.com/en/get-started/using-github/github-flow):

1. Branch off `main`: `git checkout -b feature/short-description`.
2. Commit your changes and push the branch.
3. Open a pull request into `main` — CI runs automatically.
4. Merge once CI is green (and review, if you're not working solo).

Recommended repo settings once pushed: **Settings → Branches → Add branch
protection rule** for `main`, requiring the `Backend (Python)` and
`Frontend (React)` CI checks to pass before merging.

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | Runs the Vite dev server for the client |
| `npm run build` | Builds the client for production |
| `npm test -w client` | Runs frontend tests (Vitest) |
| `cd server && pytest` | Runs backend tests (pytest) |
| `cd server && ruff check .` | Lints the backend |
| `cd server && python -m app.db.seed` | Seeds sample e-commerce data (idempotent; pass `--force` to reseed) |
| `cd server && python -m app.db.migrate` | Applies `server/app/db/schema.sql` |

## License

[MIT](LICENSE) — feel free to learn from, fork, or reuse this project.

## History

This started as a Node.js/Express/TypeScript backend, fully built and
verified working end-to-end with a real OpenAI key. It was then ported
line-for-line to Python/FastAPI (identical REST contract, verified against
the same unmodified React frontend), and the Node version was retired in
favor of the Python one. The shared TypeScript API types that used to live in
a separate `shared/` workspace package now live in `client/src/types/`, since
the client is the only remaining TypeScript consumer.
