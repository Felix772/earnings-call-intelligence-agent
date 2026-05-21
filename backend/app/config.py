import os
from functools import lru_cache


class Settings:
    database_url: str = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/earnings_agent")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    openai_embedding_model: str = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
    alpha_vantage_api_key: str = os.getenv("ALPHA_VANTAGE_API_KEY", "")
    fmp_api_key: str = os.getenv("FMP_API_KEY", "")
    app_env: str = os.getenv("APP_ENV", "local")


@lru_cache()
def get_settings() -> Settings:
    return Settings()
