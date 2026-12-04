from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables or root .env."""

    DATABASE_URL: str = "postgresql+asyncpg://ops_admin:ops_secret_password@localhost:5432/agentic_ops"
    GEMINI_API_KEY: str = "your_key_here"
    PHOENIX_COLLECTOR_ENDPOINT: str = "http://localhost:6006"

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

