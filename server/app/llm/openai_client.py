from openai import OpenAI

from app.config import require_openai_key

_client: OpenAI | None = None


def get_openai_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=require_openai_key())
    return _client
