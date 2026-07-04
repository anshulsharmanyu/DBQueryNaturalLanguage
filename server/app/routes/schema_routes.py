from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.db.schema_introspection import get_schema_description

router = APIRouter(prefix="/api")


@router.get("/schema")
def schema():
    return JSONResponse(content=get_schema_description().model_dump(by_alias=True))
