from app.db.schema_introspection import get_schema_description
from app.validation.allowed_schema import AllowedSchema, build_allowed_schema


def allowed_schema_from_live_db() -> AllowedSchema:
    return build_allowed_schema(get_schema_description())
