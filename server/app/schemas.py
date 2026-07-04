"""
API contract models — field names here are aliased to camelCase so the JSON
over the wire matches shared/apiTypes.ts exactly, letting the existing React
frontend work unchanged against this Python backend. Internal Python code
uses snake_case (idiomatic); only serialization is camelCase.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ClarificationTurn(ApiModel):
    question: str
    answer: str


class GenerateRequest(ApiModel):
    question: str
    clarifications: list[ClarificationTurn] | None = None


class DebugInfo(ApiModel):
    system_prompt: str
    schema_context: str
    raw_model_json: str
    validation_warnings: list[str]


class GenerateReadyResponse(ApiModel):
    status: Literal["ready"] = "ready"
    sql: str
    explanation: str
    assumptions: list[str]
    warnings: list[str]
    can_run: Literal[True] = True
    debug: DebugInfo | None = None


class GenerateNeedsClarificationResponse(ApiModel):
    status: Literal["needs_clarification"] = "needs_clarification"
    clarifying_question: str
    debug: DebugInfo | None = None


class GenerateUnanswerableResponse(ApiModel):
    status: Literal["unanswerable"] = "unanswerable"
    unanswerable_reason: str
    debug: DebugInfo | None = None


GenerateResponse = Annotated[
    GenerateReadyResponse | GenerateNeedsClarificationResponse | GenerateUnanswerableResponse,
    Field(discriminator="status"),
]


class RetryRequest(ApiModel):
    question: str
    previous_sql: str
    error: str


class ExecuteRequest(ApiModel):
    sql: str


class ExecuteResponse(ApiModel):
    columns: list[str]
    rows: list[dict]
    row_count: int
    truncated: bool
    execution_time_ms: int


class ErrorDetail(ApiModel):
    message: str
    details: list[str] | None = None
    stage: Literal["llm", "validation", "execution"] | None = None


class ApiErrorPayload(ApiModel):
    error: ErrorDetail


class SchemaColumn(ApiModel):
    name: str
    type: str
    nullable: bool
    is_primary_key: bool


class SchemaForeignKey(ApiModel):
    column: str
    references_table: str
    references_column: str


class SchemaTable(ApiModel):
    name: str
    columns: list[SchemaColumn]
    foreign_keys: list[SchemaForeignKey]


class SchemaDescription(ApiModel):
    tables: list[SchemaTable]
