from app.schemas import SchemaColumn, SchemaDescription, SchemaTable
from app.validation.allowed_schema import build_allowed_schema

SCHEMA = SchemaDescription(
    tables=[
        SchemaTable(
            name="Customers",
            columns=[
                SchemaColumn(name="Id", type="INTEGER", nullable=True, is_primary_key=True),
                SchemaColumn(name="Email", type="TEXT", nullable=False, is_primary_key=False),
            ],
            foreign_keys=[],
        )
    ]
)

allowed = build_allowed_schema(SCHEMA)


def test_has_table_is_case_insensitive():
    assert allowed.has_table("customers") is True
    assert allowed.has_table("Customers") is True
    assert allowed.has_table("CUSTOMERS") is True


def test_has_table_rejects_unknown_table():
    assert allowed.has_table("orders") is False


def test_has_column_is_case_insensitive():
    assert allowed.has_column("customers", "email") is True
    assert allowed.has_column("CUSTOMERS", "EMAIL") is True


def test_has_column_rejects_unknown_column():
    assert allowed.has_column("customers", "ssn") is False


def test_has_column_rejects_unknown_table_entirely():
    assert allowed.has_column("orders", "id") is False


def test_table_names_lowercased():
    assert allowed.table_names() == ["customers"]
