import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException, RequestValidationError
from fastapi.responses import JSONResponse

from app.validation.errors import (
    ForbiddenStatementError,
    LlmError,
    QueryExecutionError,
    SqlSemanticError,
    SqlSyntaxError,
)

logger = logging.getLogger("dbquery")


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(SqlSyntaxError)
    async def _sql_syntax_error(_: Request, exc: SqlSyntaxError):
        return JSONResponse(status_code=400, content={"error": {"message": str(exc), "stage": "validation"}})

    @app.exception_handler(ForbiddenStatementError)
    async def _forbidden_statement_error(_: Request, exc: ForbiddenStatementError):
        return JSONResponse(status_code=400, content={"error": {"message": str(exc), "stage": "validation"}})

    @app.exception_handler(SqlSemanticError)
    async def _sql_semantic_error(_: Request, exc: SqlSemanticError):
        return JSONResponse(
            status_code=400,
            content={"error": {"message": str(exc), "details": exc.details, "stage": "validation"}},
        )

    @app.exception_handler(QueryExecutionError)
    async def _query_execution_error(_: Request, exc: QueryExecutionError):
        return JSONResponse(status_code=500, content={"error": {"message": str(exc), "stage": "execution"}})

    @app.exception_handler(LlmError)
    async def _llm_error(_: Request, exc: LlmError):
        return JSONResponse(status_code=502, content={"error": {"message": str(exc), "stage": "llm"}})

    @app.exception_handler(RequestValidationError)
    async def _request_validation_error(_: Request, exc: RequestValidationError):
        details = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]
        return JSONResponse(
            status_code=400,
            content={"error": {"message": "Invalid request.", "details": details, "stage": "validation"}},
        )

    @app.exception_handler(HTTPException)
    async def _http_exception(_: Request, exc: HTTPException):
        # Lets dependencies (e.g. the rate limiter) raise HTTPException(detail={"error": {...}})
        # and have it pass through untouched, while other HTTPExceptions (404s, etc.)
        # still get wrapped into the same {"error": {...}} contract shape.
        if isinstance(exc.detail, dict) and "error" in exc.detail:
            content = exc.detail
        else:
            content = {"error": {"message": str(exc.detail)}}
        return JSONResponse(status_code=exc.status_code, content=content)

    @app.exception_handler(Exception)
    async def _unhandled_exception(_: Request, exc: Exception):
        logger.exception("unhandled error", exc_info=exc)
        return JSONResponse(status_code=500, content={"error": {"message": "Internal server error."}})
