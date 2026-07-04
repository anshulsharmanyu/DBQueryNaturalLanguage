"""
generate_sql() is the one function that talks to OpenAI. These tests mock
get_openai_client() entirely (no network calls, no API key needed beyond the
dummy one temp_db_env sets) so they can exercise the orchestration logic —
error handling, and the clarification round-limit enforcement — deterministically.
"""

from unittest.mock import MagicMock

import pytest

from app.llm.nl_to_sql import generate_sql
from app.llm.types import GenerateSqlModelOutput
from app.validation.errors import LlmError


def make_completion(parsed=None, refusal=None, content="{}", no_choices=False, no_message=False):
    completion = MagicMock()
    if no_choices:
        completion.choices = []
        return completion
    message = MagicMock()
    message.refusal = refusal
    message.parsed = parsed
    message.content = content
    choice = MagicMock()
    choice.message = None if no_message else message
    completion.choices = [choice]
    return completion


def patch_client(monkeypatch, completion):
    fake_client = MagicMock()
    fake_client.beta.chat.completions.parse.return_value = completion
    monkeypatch.setattr("app.llm.nl_to_sql.get_openai_client", lambda: fake_client)
    return fake_client


class TestGenerateSql:
    def test_returns_parsed_output_on_success(self, temp_db_env, monkeypatch):
        parsed = GenerateSqlModelOutput(
            status="ready",
            sql="SELECT 1",
            explanation="e",
            assumptions=[],
            clarifying_question=None,
            unanswerable_reason=None,
        )
        patch_client(monkeypatch, make_completion(parsed=parsed))

        result = generate_sql("how many?")

        assert result.output.status == "ready"
        assert result.output.sql == "SELECT 1"
        assert "categories" in result.schema_context  # sanity: the real live schema was used

    def test_raises_llm_error_when_sdk_call_fails(self, temp_db_env, monkeypatch):
        fake_client = MagicMock()
        fake_client.beta.chat.completions.parse.side_effect = RuntimeError("network exploded")
        monkeypatch.setattr("app.llm.nl_to_sql.get_openai_client", lambda: fake_client)

        with pytest.raises(LlmError, match="network exploded"):
            generate_sql("q")

    def test_raises_llm_error_on_empty_choices(self, temp_db_env, monkeypatch):
        patch_client(monkeypatch, make_completion(no_choices=True))

        with pytest.raises(LlmError, match="no response"):
            generate_sql("q")

    def test_raises_llm_error_on_missing_message(self, temp_db_env, monkeypatch):
        patch_client(monkeypatch, make_completion(no_message=True))

        with pytest.raises(LlmError, match="no response"):
            generate_sql("q")

    def test_raises_llm_error_on_refusal(self, temp_db_env, monkeypatch):
        patch_client(monkeypatch, make_completion(refusal="can't help with that"))

        with pytest.raises(LlmError, match="declined to respond"):
            generate_sql("q")

    def test_raises_llm_error_when_parsed_is_none(self, temp_db_env, monkeypatch):
        patch_client(monkeypatch, make_completion(parsed=None))

        with pytest.raises(LlmError, match="did not match"):
            generate_sql("q")

    def test_force_ready_rejects_repeated_clarification_request(self, temp_db_env, monkeypatch):
        from app.config import get_settings
        from app.schemas import ClarificationTurn

        settings = get_settings()
        clarifications = [ClarificationTurn(question="q", answer="a")] * settings.max_clarification_rounds

        parsed = GenerateSqlModelOutput(
            status="needs_clarification",
            sql=None,
            explanation=None,
            assumptions=[],
            clarifying_question="another one?",
            unanswerable_reason=None,
        )
        patch_client(monkeypatch, make_completion(parsed=parsed))

        with pytest.raises(LlmError, match="round limit"):
            generate_sql("q", clarifications=clarifications)

    def test_below_round_limit_allows_clarification(self, temp_db_env, monkeypatch):
        parsed = GenerateSqlModelOutput(
            status="needs_clarification",
            sql=None,
            explanation=None,
            assumptions=[],
            clarifying_question="by what metric?",
            unanswerable_reason=None,
        )
        patch_client(monkeypatch, make_completion(parsed=parsed))

        result = generate_sql("q", clarifications=None)  # 0 rounds used, below the limit

        assert result.output.status == "needs_clarification"
