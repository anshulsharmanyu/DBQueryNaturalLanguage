import pytest

from app.schemas import SchemaColumn, SchemaDescription, SchemaForeignKey, SchemaTable
from app.validation.allowed_schema import build_allowed_schema
from app.validation.errors import ForbiddenStatementError, SqlSemanticError, SqlSyntaxError
from app.validation.sql_validator import validate_sql

TEST_SCHEMA = SchemaDescription(
    tables=[
        SchemaTable(
            name="customers",
            columns=[
                SchemaColumn(name="id", type="INTEGER", nullable=True, is_primary_key=True),
                SchemaColumn(name="first_name", type="TEXT", nullable=False, is_primary_key=False),
            ],
            foreign_keys=[],
        ),
        SchemaTable(
            name="orders",
            columns=[
                SchemaColumn(name="id", type="INTEGER", nullable=True, is_primary_key=True),
                SchemaColumn(name="customer_id", type="INTEGER", nullable=False, is_primary_key=False),
                SchemaColumn(name="order_date", type="TEXT", nullable=False, is_primary_key=False),
            ],
            foreign_keys=[
                SchemaForeignKey(column="customer_id", references_table="customers", references_column="id")
            ],
        ),
    ]
)

allowed_schema = build_allowed_schema(TEST_SCHEMA)


def test_accepts_valid_select_and_injects_default_limit():
    result = validate_sql("SELECT id, first_name FROM customers", allowed_schema)
    assert result.effective_limit == 200
    # Actual SQL requests one extra row (effective_limit + 1) so the executor
    # can detect truncation instead of silently hiding rows past the limit.
    assert "LIMIT 201" in result.sql.upper()


def test_accepts_valid_join():
    result = validate_sql(
        "SELECT c.first_name, o.order_date FROM customers c JOIN orders o ON o.customer_id = c.id",
        allowed_schema,
    )
    assert result.sql


def test_rejects_empty_sql():
    with pytest.raises(SqlSyntaxError):
        validate_sql("   ", allowed_schema)


def test_rejects_drop_table():
    with pytest.raises(ForbiddenStatementError):
        validate_sql("DROP TABLE customers", allowed_schema)


def test_rejects_delete():
    with pytest.raises(ForbiddenStatementError):
        validate_sql("DELETE FROM customers", allowed_schema)


def test_rejects_update():
    with pytest.raises(ForbiddenStatementError):
        validate_sql("UPDATE customers SET first_name = 'x'", allowed_schema)


def test_rejects_insert():
    with pytest.raises(ForbiddenStatementError):
        validate_sql("INSERT INTO customers (first_name) VALUES ('x')", allowed_schema)


def test_rejects_attach_database():
    # ATTACH isn't valid syntax under sqlglot's sqlite dialect at all, so it
    # surfaces as a syntax error rather than ForbiddenStatementError — still
    # correctly rejected either way.
    with pytest.raises((ForbiddenStatementError, SqlSyntaxError)):
        validate_sql("ATTACH DATABASE 'x' AS y", allowed_schema)


def test_rejects_multiple_statements():
    with pytest.raises(ForbiddenStatementError):
        validate_sql("SELECT * FROM customers; DROP TABLE customers;", allowed_schema)


def test_rejects_unknown_tables():
    with pytest.raises(SqlSemanticError):
        validate_sql("SELECT * FROM secrets", allowed_schema)


def test_rejects_unknown_columns_attributed_to_known_table():
    with pytest.raises(SqlSemanticError):
        validate_sql("SELECT customers.ssn FROM customers", allowed_schema)


def test_does_not_block_unattributed_aggregate_columns():
    result = validate_sql("SELECT COUNT(*) FROM customers", allowed_schema)
    assert result.sql


def test_clamps_oversized_limit_and_warns():
    result = validate_sql("SELECT * FROM customers LIMIT 999999", allowed_schema)
    assert result.effective_limit == 500
    assert "LIMIT 501" in result.sql.upper()
    assert len(result.warnings) > 0


def test_leaves_reasonable_explicit_limit_as_effective_limit():
    result = validate_sql("SELECT * FROM customers LIMIT 10", allowed_schema)
    assert result.effective_limit == 10
    assert "LIMIT 11" in result.sql.upper()
    assert len(result.warnings) == 0


def test_preserves_offset_while_padding_limit():
    result = validate_sql("SELECT * FROM customers LIMIT 10 OFFSET 20", allowed_schema)
    assert result.effective_limit == 10
    assert "LIMIT 11" in result.sql.upper()
    assert "OFFSET 20" in result.sql.upper()


def test_rejects_invalid_sql_syntax():
    with pytest.raises(SqlSyntaxError):
        validate_sql("SELECT FROM WHERE", allowed_schema)


def test_allows_union_of_two_valid_selects():
    result = validate_sql("SELECT id FROM customers UNION SELECT id FROM orders", allowed_schema)
    assert result.sql


def test_allows_cte_referencing_real_tables():
    result = validate_sql(
        "WITH recent_orders AS (SELECT * FROM orders) SELECT * FROM recent_orders",
        allowed_schema,
    )
    assert result.sql
