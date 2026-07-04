from app.schemas import SchemaDescription


class AllowedSchema:
    """Case-insensitive allowlist derived from live schema introspection
    (SQLite table/column names are case-insensitive by default)."""

    def __init__(self, schema: SchemaDescription):
        self._columns_by_table: dict[str, set[str]] = {
            table.name.lower(): {col.name.lower() for col in table.columns} for table in schema.tables
        }

    def has_table(self, table_name: str) -> bool:
        return table_name.lower() in self._columns_by_table

    def has_column(self, table_name: str, column_name: str) -> bool:
        columns = self._columns_by_table.get(table_name.lower())
        return column_name.lower() in columns if columns else False

    def table_names(self) -> list[str]:
        return list(self._columns_by_table.keys())


def build_allowed_schema(schema: SchemaDescription) -> AllowedSchema:
    return AllowedSchema(schema)
