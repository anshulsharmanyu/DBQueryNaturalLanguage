from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Optional here so `python -m app.db.migrate` / seed can run without a key.
    # require_openai_key() below enforces presence for anything that actually calls the LLM.
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    port: int = 4000
    db_path: str = "./data/app.db"
    row_limit_default: int = 200
    row_limit_max: int = 500
    max_clarification_rounds: int = 2
    node_env: str = "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def require_openai_key() -> str:
    """Fails fast with a clear message when something is about to call OpenAI
    but no key is configured, rather than letting the SDK throw an opaque
    401 later."""
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Copy server/.env.example to server/.env "
            "and fill in a key before starting the server."
        )
    return settings.openai_api_key
