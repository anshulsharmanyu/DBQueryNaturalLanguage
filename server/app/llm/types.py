from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel


class GenerateSqlModelOutput(BaseModel):
    """Passed directly to OpenAI as `response_format` — Structured Outputs
    guarantees the model's reply matches this shape exactly."""

    status: Literal["ready", "needs_clarification", "unanswerable"]
    sql: str | None
    explanation: str | None
    assumptions: list[str]
    clarifying_question: str | None
    unanswerable_reason: str | None


@dataclass
class PreviousAttempt:
    sql: str
    error: str
