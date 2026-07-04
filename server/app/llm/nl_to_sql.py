from dataclasses import dataclass

from app.config import get_settings
from app.db.schema_introspection import get_schema_description
from app.llm.openai_client import get_openai_client
from app.llm.prompt_builder import build_messages
from app.llm.types import GenerateSqlModelOutput, PreviousAttempt
from app.schemas import ClarificationTurn
from app.validation.errors import LlmError


@dataclass
class GenerateSqlResult:
    output: GenerateSqlModelOutput
    system_prompt: str
    schema_context: str
    raw_model_json: str


def generate_sql(
    question: str,
    clarifications: list[ClarificationTurn] | None = None,
    previous_attempt: PreviousAttempt | None = None,
) -> GenerateSqlResult:
    settings = get_settings()
    schema = get_schema_description()
    rounds_used = len(clarifications or [])
    force_ready = rounds_used >= settings.max_clarification_rounds

    system_prompt, schema_context, messages = build_messages(
        question, clarifications, previous_attempt, force_ready, schema
    )

    client = get_openai_client()
    try:
        completion = client.beta.chat.completions.parse(
            model=settings.openai_model,
            messages=messages,
            response_format=GenerateSqlModelOutput,
            temperature=0,
        )
    except Exception as err:  # OpenAI SDK raises various APIError subclasses
        raise LlmError(str(err)) from err

    choice = completion.choices[0] if completion.choices else None
    if choice is None or choice.message is None:
        raise LlmError("OpenAI returned no response.")
    if choice.message.refusal:
        raise LlmError(f"Model declined to respond: {choice.message.refusal}")

    parsed = choice.message.parsed
    if parsed is None:
        raise LlmError("Model response did not match the expected structured format.")

    if force_ready and parsed.status == "needs_clarification":
        raise LlmError(
            "Model asked for clarification again despite the round limit being reached. Please rephrase your question."
        )

    return GenerateSqlResult(
        output=parsed,
        system_prompt=system_prompt,
        schema_context=schema_context,
        raw_model_json=choice.message.content or parsed.model_dump_json(),
    )
