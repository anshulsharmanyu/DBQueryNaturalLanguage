from app.db.schema_introspection import get_schema_description


def test_introspects_all_expected_tables(temp_db_env):
    schema = get_schema_description()
    table_names = {t.name for t in schema.tables}
    assert table_names == {"categories", "customers", "products", "orders", "order_items"}


def test_introspects_columns_and_types(temp_db_env):
    schema = get_schema_description()
    categories = next(t for t in schema.tables if t.name == "categories")
    columns_by_name = {c.name: c for c in categories.columns}

    assert columns_by_name["id"].is_primary_key is True
    assert columns_by_name["id"].type == "INTEGER"
    assert columns_by_name["name"].nullable is False
    assert columns_by_name["description"].nullable is True


def test_introspects_foreign_keys(temp_db_env):
    schema = get_schema_description()
    order_items = next(t for t in schema.tables if t.name == "order_items")
    fk_columns = {fk.column: fk for fk in order_items.foreign_keys}

    assert fk_columns["product_id"].references_table == "products"
    assert fk_columns["product_id"].references_column == "id"
    assert fk_columns["order_id"].references_table == "orders"


def test_caches_result_until_invalidated(temp_db_env):
    from app.db.schema_introspection import get_schema_description, invalidate_schema_cache

    first = get_schema_description()
    # Even if the underlying connection were swapped out, a cached call
    # should return the same object rather than re-querying.
    second = get_schema_description()
    assert first is second

    invalidate_schema_cache()
    third = get_schema_description()
    assert third is not first
    assert third == first  # same data, just a fresh object
