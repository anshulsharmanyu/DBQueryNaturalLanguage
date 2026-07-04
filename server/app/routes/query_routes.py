from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.llm.nl_to_sql import GenerateSqlResult, generate_sql
from app.llm.types import PreviousAttempt
from app.middleware.rate_limiter import rate_limiter
from app.query.query_executor import execute_read_only_query
from app.schemas import (
    DebugInfo,
    ExecuteRequest,
    GenerateNeedsClarificationResponse,
    GenerateReadyResponse,
    GenerateRequest,
    GenerateUnanswerableResponse,
    RetryRequest,
)
from app.validation.errors import ForbiddenStatementError, SqlSemanticError, SqlSyntaxError
from app.validation.live_allowed_schema import allowed_schema_from_live_db
from app.validation.sql_validator import validate_sql

router = APIRouter(prefix="/api/query", dependencies=[Depends(rate_limiter)])

_VALIDATION_ERRORS = (SqlSyntaxError, ForbiddenStatementError, SqlSemanticError)


def _to_debug(result: GenerateSqlResult, validation_warnings: list[str]) -> DebugInfo:
    return DebugInfo(
        system_prompt=result.system_prompt,
        schema_context=result.schema_context,
        raw_model_json=result.raw_model_json,
        validation_warnings=validation_warnings,
    )


def _non_ready_response(result: GenerateSqlResult) -> JSONResponse:
    output = result.output
    if output.status == "needs_clarification":
        body = GenerateNeedsClarificationResponse(
            clarifying_question=output.clarifying_question or "Could you clarify your question?",
            debug=_to_debug(result, []),
        )
    else:
        body = GenerateUnanswerableResponse(
            unanswerable_reason=output.unanswerable_reason
            or "This question can't be answered from the available data.",
            debug=_to_debug(result, []),
        )
    return JSONResponse(status_code=200, content=body.model_dump(by_alias=True))


def _ready_response(result: GenerateSqlResult, sql: str, warnings: list[str]) -> JSONResponse:
    body = GenerateReadyResponse(
        sql=sql,
        explanation=result.output.explanation or "",
        assumptions=result.output.assumptions,
        warnings=warnings,
        debug=_to_debug(result, warnings),
    )
    return JSONResponse(status_code=200, content=body.model_dump(by_alias=True))


def _validation_failed_response(sql: str, explanation: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "status": "ready",
            "sql": sql,
            "explanation": explanation,
            "canRun": False,
            "error": {"message": message, "stage": "validation"},
        },
    )


@router.post("/generate")
def generate(body: GenerateRequest):
    allowed_schema = allowed_schema_from_live_db()

    result = generate_sql(question=body.question, clarifications=body.clarifications)

    if result.output.status != "ready":
        return _non_ready_response(result)

    first_sql = result.output.sql or ""
    try:
        validated = validate_sql(first_sql, allowed_schema)
        return _ready_response(result, validated.sql, validated.warnings)
    except _VALIDATION_ERRORS as first_err:
        # One internal retry: feed the validation error back to the model.
        # The result must still be confirmed by the user via /execute — never auto-run.
        result = generate_sql(
            question=body.question,
            clarifications=body.clarifications,
            previous_attempt=PreviousAttempt(sql=first_sql, error=str(first_err)),
        )

        if result.output.status != "ready":
            return _non_ready_response(result)

        second_sql = result.output.sql or ""
        try:
            validated = validate_sql(second_sql, allowed_schema)
            return _ready_response(result, validated.sql, validated.warnings)
        except _VALIDATION_ERRORS as second_err:
            return _validation_failed_response(second_sql, result.output.explanation or "", str(second_err))


@router.post("/execute")
def execute(body: ExecuteRequest):
    allowed_schema = allowed_schema_from_live_db()
    validated = validate_sql(body.sql, allowed_schema)
    result = execute_read_only_query(validated.sql, validated.effective_limit)
    return JSONResponse(status_code=200, content=result.model_dump(by_alias=True))


@router.post("/retry")
def retry(body: RetryRequest):
    allowed_schema = allowed_schema_from_live_db()

    result = generate_sql(
        question=body.question,
        previous_attempt=PreviousAttempt(sql=body.previous_sql, error=body.error),
    )

    if result.output.status != "ready":
        return _non_ready_response(result)

    sql = result.output.sql or ""
    try:
        validated = validate_sql(sql, allowed_schema)
        return _ready_response(result, validated.sql, validated.warnings)
    except _VALIDATION_ERRORS as err:
        return _validation_failed_response(sql, result.output.explanation or "", str(err))
