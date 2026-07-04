from app.llm.prompt_builder import build_messages, build_system_prompt, render_schema_context
from app.llm.types import PreviousAttempt
from app.schemas import ClarificationTurn, SchemaColumn, SchemaDescription, SchemaForeignKey, SchemaTable

SCHEMA = SchemaDescription(
    tables=[
        SchemaTable(
            name="customers",
            columns=[SchemaColumn(name="id", type="INTEGER", nullable=True, is_primary_key=True)],
            foreign_keys=[],
        ),
        SchemaTable(
            name="orders",
            columns=[
                SchemaColumn(name="id", type="INTEGER", nullable=True, is_primary_key=True),
                SchemaColumn(name="customer_id", type="INTEGER", nullable=False, is_primary_key=False),
            ],
            foreign_keys=[SchemaForeignKey(column="customer_id", references_table="customers", references_column="id")],
        ),
    ]
)


def test_render_schema_context_includes_tables_columns_and_pk_marker():
    context = render_schema_context(SCHEMA)
    assert "customers(id INTEGER PK)" in context
    assert "orders(id INTEGER PK, customer_id INTEGER)" in context


def test_render_schema_context_includes_foreign_keys():
    context = render_schema_context(SCHEMA)
    assert "FKs: customer_id -> customers.id" in context


def test_system_prompt_declares_sqlite_only():
    prompt = build_system_prompt("schema goes here", force_ready=False)
    assert "This database is SQLite" in prompt
    assert "schema goes here" in prompt


def test_system_prompt_includes_pattern_cheatsheet_and_examples():
    prompt = build_system_prompt("s", force_ready=False)
    assert "Quarter bucket" in prompt
    assert "total revenue by category last month" in prompt


def test_system_prompt_forced_clause_only_appears_when_requested():
    normal_prompt = build_system_prompt("s", force_ready=False)
    forced_prompt = build_system_prompt("s", force_ready=True)
    assert "Do NOT ask another clarifying question" not in normal_prompt
    assert "Do NOT ask another clarifying question" in forced_prompt


def test_build_messages_starts_with_system_and_question():
    _, _, messages = build_messages("how many orders?", None, None, False, SCHEMA)
    assert messages[0]["role"] == "system"
    assert "customers(id INTEGER PK)" in messages[0]["content"]
    assert messages[1] == {"role": "user", "content": "how many orders?"}
    assert len(messages) == 2


def test_build_messages_appends_clarification_history_in_order():
    clarifications = [ClarificationTurn(question="By what metric?", answer="Total spend")]
    _, _, messages = build_messages("top customers", clarifications, None, False, SCHEMA)

    assert messages[2] == {"role": "assistant", "content": "Clarifying question: By what metric?"}
    assert messages[3] == {"role": "user", "content": "Total spend"}


def test_build_messages_appends_previous_attempt_as_retry_context():
    previous = PreviousAttempt(sql="SELECT * FROM ghosts", error="unknown table: ghosts")
    _, _, messages = build_messages("q", None, previous, False, SCHEMA)

    retry_message = messages[-1]
    assert retry_message["role"] == "user"
    assert "SELECT * FROM ghosts" in retry_message["content"]
    assert "unknown table: ghosts" in retry_message["content"]


def test_build_messages_returns_matching_schema_context_and_system_prompt():
    system_prompt, schema_context, _ = build_messages("q", None, None, False, SCHEMA)
    assert schema_context in system_prompt
    assert "customers(id INTEGER PK)" in schema_context
