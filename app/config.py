from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    app_env: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_database: str = "bob_ai"
    upstream_jwt_secret: str | None = None
    upstream_jwt_algorithm: str = "HS256"
    upstream_jwks_url: str | None = None
    upstream_jwt_issuer: str | None = None
    upstream_jwt_audience: str | None = None
    ai_token_secret: str = "development-only-change-this-secret-32-chars"
    ai_token_ttl_seconds: int = 900
    ai_token_issuer: str = "bob-ai"
    ai_token_audience: str = "bob-agent"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
    openai_vision_model: str = "gpt-4.1-mini"
    openai_fallback_model: str | None = None
    brave_search_api_key: str | None = None
    openai_max_output_tokens: int = 3000
    web_search_timeout_seconds: int = Field(default=45, ge=1, le=300)
    max_upload_bytes: int = 10 * 1024 * 1024
    run_timeout_seconds: int = 600
    model_max_calls: int = 15
    tool_max_calls: int = 20
    web_max_searches: int = 6
    web_max_pages: int = 8
    run_max_images: int = 5
    cors_origins: str = ""

@lru_cache
def get_settings() -> Settings:
    return Settings()
