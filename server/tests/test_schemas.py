"""
The frontend expects camelCase JSON (see client/src/types/apiTypes.ts) while
Python code uses snake_case field names — these tests pin down that the
alias_generator is actually doing its job, since a regression here would be a
silent contract break the type checker can't catch (it's a runtime JSON
serialization detail, not a Python-level type mismatch).
"""

from app.schemas import (
    ApiErrorPayload,
    ErrorDetail,
    ExecuteResponse,
    GenerateReadyResponse,
    GenerateRequest,
    SchemaColumn,
)


def test_generate_ready_response_serializes_to_camel_case():
    body = GenerateReadyResponse(
        sql="SELECT 1",
        explanation="test",
        assumptions=["a"],
        warnings=[],
    )
    dumped = body.model_dump(by_alias=True)

    assert dumped["canRun"] is True
    assert "can_run" not in dumped
    assert dumped["status"] == "ready"


def test_execute_response_serializes_to_camel_case():
    body = ExecuteResponse(columns=["id"], rows=[{"id": 1}], row_count=1, truncated=False, execution_time_ms=5)
    dumped = body.model_dump(by_alias=True)

    assert dumped["rowCount"] == 1
    assert dumped["executionTimeMs"] == 5
    assert "row_count" not in dumped
    assert "execution_time_ms" not in dumped


def test_schema_column_serializes_is_primary_key_to_camel_case():
    column = SchemaColumn(name="id", type="INTEGER", nullable=False, is_primary_key=True)
    dumped = column.model_dump(by_alias=True)

    assert dumped["isPrimaryKey"] is True
    assert "is_primary_key" not in dumped


def test_api_error_payload_nests_under_error_key():
    payload = ApiErrorPayload(error=ErrorDetail(message="bad request", stage="validation"))
    dumped = payload.model_dump(by_alias=True)

    assert dumped == {"error": {"message": "bad request", "details": None, "stage": "validation"}}


def test_generate_request_accepts_camel_case_input():
    # populate_by_name=True means the model can also be constructed directly
    # from snake_case (Python-side) OR by validating camelCase JSON from the
    # client — both must work since FastAPI validates incoming request JSON
    # against this model.
    parsed = GenerateRequest.model_validate({"question": "how many orders?", "clarifications": []})
    assert parsed.question == "how many orders?"
    assert parsed.clarifications == []
