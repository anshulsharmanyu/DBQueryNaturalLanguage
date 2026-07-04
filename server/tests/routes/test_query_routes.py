"""
Route tests mock app.routes.query_routes.generate_sql (the only OpenAI-calling
function reached from these endpoints) so the suite runs offline, deterministically,
and without an API key — while still exercising the real validator and real
(temp, isolated) SQLite database for everything downstream of the mocked LLM call.
"""

from unittest.mock import Mock

from app.llm.nl_to_sql import GenerateSqlResult
from app.llm.types import GenerateSqlModelOutput


def make_result(status: str, **overrides) -> GenerateSqlResult:
    defaults = {
        "sql": None,
        "explanation": "an explanation",
        "assumptions": [],
        "clarifying_question": None,
        "unanswerable_reason": None,
    }
    defaults.update(overrides)
    output = GenerateSqlModelOutput(status=status, **defaults)
    return GenerateSqlResult(
        output=output, system_prompt="system prompt", schema_context="schema context", raw_model_json="{}"
    )


class TestGenerateEndpoint:
    def test_ready_valid_sql_returns_200_with_can_run(self, client, monkeypatch):
        fake = make_result("ready", sql="SELECT * FROM categories")
        monkeypatch.setattr("app.routes.query_routes.generate_sql", Mock(return_value=fake))

        resp = client.post("/api/query/generate", json={"question": "list categories"})

        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ready"
        assert body["canRun"] is True
        assert "LIMIT" in body["sql"].upper()

    def test_needs_clarification_passes_through(self, client, monkeypatch):
        fake = make_result("needs_clarification", clarifying_question="By what metric?")
        monkeypatch.setattr("app.routes.query_routes.generate_sql", Mock(return_value=fake))

        resp = client.post("/api/query/generate", json={"question": "top customers"})

        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "needs_clarification"
        assert body["clarifyingQuestion"] == "By what metric?"

    def test_unanswerable_passes_through(self, client, monkeypatch):
        fake = make_result("unanswerable", unanswerable_reason="not related to this data")
        monkeypatch.setattr("app.routes.query_routes.generate_sql", Mock(return_value=fake))

        resp = client.post("/api/query/generate", json={"question": "what's the weather"})

        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "unanswerable"
        assert body["unanswerableReason"] == "not related to this data"

    def test_invalid_sql_triggers_one_retry_then_succeeds(self, client, monkeypatch):
        first = make_result("ready", sql="SELECT * FROM secrets")  # unknown table -> validation fails
        second = make_result("ready", sql="SELECT * FROM categories")  # valid on retry
        mock = Mock(side_effect=[first, second])
        monkeypatch.setattr("app.routes.query_routes.generate_sql", mock)

        resp = client.post("/api/query/generate", json={"question": "q"})

        assert resp.status_code == 200
        assert resp.json()["canRun"] is True
        assert mock.call_count == 2
        # The retry call should have been given the exact validation error as context.
        second_call = mock.call_args_list[1]
        assert second_call.kwargs["previous_attempt"].sql == "SELECT * FROM secrets"
        assert "secrets" in second_call.kwargs["previous_attempt"].error

    def test_invalid_sql_both_times_returns_422_not_500(self, client, monkeypatch):
        bad = make_result("ready", sql="SELECT * FROM secrets")
        mock = Mock(side_effect=[bad, bad])
        monkeypatch.setattr("app.routes.query_routes.generate_sql", mock)

        resp = client.post("/api/query/generate", json={"question": "q"})

        assert resp.status_code == 422
        body = resp.json()
        assert body["canRun"] is False
        assert "secrets" in body["error"]["message"]

    def test_malicious_sql_from_model_never_reaches_the_frontend_as_runnable(self, client, monkeypatch):
        bad = make_result("ready", sql="DROP TABLE customers")
        mock = Mock(side_effect=[bad, bad])
        monkeypatch.setattr("app.routes.query_routes.generate_sql", mock)

        resp = client.post("/api/query/generate", json={"question": "q"})

        assert resp.status_code == 422
        assert resp.json()["canRun"] is False

    def test_missing_question_field_returns_400(self, client):
        resp = client.post("/api/query/generate", json={})
        assert resp.status_code == 400
        assert resp.json()["error"]["stage"] == "validation"


class TestExecuteEndpoint:
    def test_valid_select_executes_and_returns_results(self, client):
        resp = client.post("/api/query/execute", json={"sql": "SELECT * FROM categories"})

        assert resp.status_code == 200
        body = resp.json()
        assert "rows" in body
        assert body["truncated"] is False

    def test_drop_table_rejected_before_execution(self, client):
        resp = client.post("/api/query/execute", json={"sql": "DROP TABLE customers"})

        assert resp.status_code == 400
        assert resp.json()["error"]["stage"] == "validation"

    def test_unknown_table_rejected(self, client):
        resp = client.post("/api/query/execute", json={"sql": "SELECT * FROM secrets"})
        assert resp.status_code == 400

    def test_multi_statement_rejected(self, client):
        resp = client.post("/api/query/execute", json={"sql": "SELECT * FROM categories; DROP TABLE categories;"})
        assert resp.status_code == 400


class TestRetryEndpoint:
    def test_retry_returns_new_ready_proposal(self, client, monkeypatch):
        fixed = make_result("ready", sql="SELECT * FROM categories")
        monkeypatch.setattr("app.routes.query_routes.generate_sql", Mock(return_value=fixed))

        resp = client.post(
            "/api/query/retry",
            json={"question": "q", "previousSql": "SELECT * FROM secrets", "error": "unknown table"},
        )

        assert resp.status_code == 200
        assert resp.json()["canRun"] is True

    def test_retry_still_invalid_returns_422_without_a_second_internal_retry(self, client, monkeypatch):
        bad = make_result("ready", sql="SELECT * FROM secrets")
        mock = Mock(return_value=bad)
        monkeypatch.setattr("app.routes.query_routes.generate_sql", mock)

        resp = client.post(
            "/api/query/retry", json={"question": "q", "previousSql": "SELECT * FROM ghosts", "error": "e"}
        )

        assert resp.status_code == 422
        assert mock.call_count == 1  # /retry never auto-retries a second time


class TestHealthAndSchemaRoutes:
    def test_health_returns_ok(self, client):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}

    def test_schema_returns_known_tables(self, client):
        resp = client.get("/api/schema")
        assert resp.status_code == 200
        table_names = {t["name"] for t in resp.json()["tables"]}
        assert table_names == {"categories", "customers", "products", "orders", "order_items"}
