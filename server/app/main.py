import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings, require_openai_key
from app.db.connection import close_connections, get_rw_connection
from app.db.migrate import migrate
from app.middleware.error_handlers import register_error_handlers
from app.routes.health_routes import router as health_router
from app.routes.query_routes import router as query_router
from app.routes.schema_routes import router as schema_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("dbquery")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Deliberately deferred to app startup (rather than module import time) so
    # importing this module for tests never touches a real DB file or requires
    # a real OPENAI_API_KEY unless the app is actually started.
    require_openai_key()  # fail fast with a clear message if no key is configured

    migrate()  # idempotent (CREATE TABLE IF NOT EXISTS), safe to run on every boot

    customer_count = get_rw_connection().execute("SELECT COUNT(*) as count FROM customers").fetchone()["count"]
    if customer_count == 0:
        logger.warning('Database has no data yet. Run "python -m app.db.seed" before asking questions.')

    yield

    close_connections()


def create_app() -> FastAPI:
    app = FastAPI(title="DBQueryNaturalLanguage (Python)", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(schema_router)
    app.include_router(query_router)

    register_error_handlers(app)

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.port, reload=True)
