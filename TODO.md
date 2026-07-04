# TODO

Checklist of build phases. Check items off as completed; add new items here
if scope shifts, so progress survives across sessions.

## 1. Backend (Python + FastAPI) — `server/`
- [x] Scaffolding: venv, `requirements.txt`, `.env.example`, `pydantic-settings` config
- [x] DB layer: `schema.sql`, `connection.py` (rw + readonly via `mode=ro` URI), `migrate.py`, `seed.py` (Faker, seed=42, dates relative to `now`), `schema_introspection.py`
- [x] Validation layer: `sql_validator.py` (sqlglot AST — SELECT-only, table/column allowlist, LIMIT+1 truncation probe), `allowed_schema.py`, `errors.py`
- [x] LLM layer: `openai_client.py`, `prompt_builder.py`, `nl_to_sql.py` (OpenAI Structured Outputs via Pydantic)
- [x] Routes: `query_routes.py` (generate/execute/retry, confirmation rules enforced), `schema_routes.py`, `health_routes.py`
- [x] Middleware: `rate_limiter.py`, `error_handlers.py` (exception -> `{"error": {...}}` contract)
- [x] Tests: 69 pytest tests (validator, allowlist, prompt builder, LLM orchestration, DB/seed, routes), ~96% coverage

## 2. Frontend (React + Vite) — `client/`
- [x] `types/apiTypes.ts` (API contract types, matches `server/app/schemas.py`)
- [x] `api/queryApi.ts`, `hooks/useQueryFlow.ts` (turn-based conversation state machine, clarification loop capped at 2 rounds server-side)
- [x] Components: QuestionInput, ClarificationPrompt, SqlPreview, ResultsTable, ErrorBanner, HistoryPanel, DebugPanel, SchemaExplorer, ChatTurn
- [x] Wired in `App.tsx`
- [x] Chat-style UI redesign: history moved to left sidebar (click scrolls to that turn), full scrollable conversation transcript instead of a single overwritable view, persistent bottom composer with example chips always visible
- [x] Tests: 31 Vitest + React Testing Library tests (state machine + QuestionInput, SqlPreview, ResultsTable, ErrorBanner)

## 3. End-to-end verification
- [x] Real `OPENAI_API_KEY` end-to-end: "total revenue by category last month" (generate → validate → execute → correct grouped results)
- [x] Genuine model-triggered clarification ("top customers" → asked to clarify by spend vs. order count)
- [x] Genuine unanswerable detection ("what's the weather" → declined)
- [x] Malicious/invalid SQL (`DROP TABLE`, unknown table, multi-statement) rejected with clear 400s before execution
- [x] Truncation flag verified accurate (forced `LIMIT 3` against 5 real rows → `truncated: true`)
- [x] Full React UI driven with Playwright against the real backend — zero console errors, results table renders correctly
- [x] Chat UI re-verified after redesign: multi-turn conversation, clarification exchange rendered inline, history scroll-to-turn, input clears after submit

## 4. Docs
- [x] `README.md`, `PROJECT_STRUCTURE.md`, `TODO.md`, `server/README.md` all reflect the current (Python-only, chat-UI) structure

## 5. GitHub readiness
- [x] Refactored `server/app/main.py` to a FastAPI `lifespan` (removes import-time side effects, unblocks route testing)
- [x] Backend test suite expanded from 18 → 69 tests, restructured into `tests/{db,validation,llm,routes}/` packages, `conftest.py` with isolated temp-DB fixtures
- [x] `ruff` lint + `pytest-cov` coverage added to backend (`pyproject.toml`, `requirements-dev.txt`)
- [x] Frontend test tooling added: Vitest + React Testing Library, 31 tests across the hook and key components
- [x] `.github/workflows/ci.yml`: backend (lint + test) and frontend (typecheck + test + build) jobs, on push/PR to `main`
- [x] `LICENSE` (MIT) added
- [x] `.gitignore` (root + `server/`) tidied: coverage artifacts, IDE folders, `.claude/`
- [x] `README.md` professionalized: badges, testing section, CI section, contributing/branch workflow, license
- [x] Verified every CI-equivalent command locally (ruff, pytest+cov, tsc, vitest, production build)
- [ ] `git init` + initial commit (next: see below)
- [ ] Push to GitHub, replace `YOUR_USERNAME` placeholder in README badge URLs, enable branch protection on `main`

## Next steps for the user
- Run `git init`, review the staged diff, then commit (exact commands provided at the end of this session).
- Create the GitHub repo (`gh repo create` or via github.com) and push `main`.
- Replace `YOUR_USERNAME` in `README.md`'s badge URLs with your actual GitHub username so the CI badge resolves.
- In the new repo's settings, add a branch protection rule on `main` requiring the `Backend (Python)` and `Frontend (React)` CI checks.
- Fill in your real name in `LICENSE` (currently `<Your Name>`).
- `server/.env` holds a real `OPENAI_API_KEY` already (gitignored, never committed) — nothing further needed to run it locally.

## Deferred / stretch goals (explicitly out of scope for v1)
- Worker-thread/subprocess-based hard query timeout/cancellation (relying on row cap + tiny dataset for now)
- Server-side query history persistence / multi-user sessions / auth
- EXPLAIN QUERY PLAN or other non-SELECT read patterns
