"""
Shared pytest fixtures.

The app's DB layer uses module-level cached connections and a settings
singleton (see app/db/connection.py, app/config.py), which is fine for a
running server but means tests must explicitly reset that cached state and
point it at an isolated temp database — otherwise tests would read/write the
real dev database at server/data/app.db.
"""

import pytest


@pytest.fixture()
def temp_db_env(monkeypatch, tmp_path):
    """Points the app at an isolated, empty (but migrated) SQLite file for
    the duration of one test, and resets all cached state afterward."""
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DB_PATH", str(db_path))
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-real")

    from app.config import get_settings

    get_settings.cache_clear()

    from app.db import connection

    connection.close_connections()

    from app.db.schema_introspection import invalidate_schema_cache

    invalidate_schema_cache()

    from app.db.migrate import migrate

    migrate()

    yield db_path

    connection.close_connections()
    get_settings.cache_clear()
    invalidate_schema_cache()


@pytest.fixture()
def seeded_db(temp_db_env):
    """Same as temp_db_env, but with deterministic sample data loaded."""
    from app.db.seed import seed

    seed(force=True)
    yield temp_db_env


@pytest.fixture()
def client(temp_db_env):
    """A FastAPI TestClient wired to the isolated temp database.

    Uses TestClient as a context manager so the app's lifespan (startup/
    shutdown) actually runs, matching real request behavior.
    """
    from fastapi.testclient import TestClient

    from app.main import create_app

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
