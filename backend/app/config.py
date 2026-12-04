from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    app_name: str = "Vigiloops API"
    app_version: str = "1.0.0"

    # Gemini AI
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # JWT Authentication
    jwt_secret_key: str = "vigiloops-dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    # Database
    database_url: str = f"sqlite:///{(BASE_DIR / 'vigiloops.db').as_posix()}"

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Safe local sandbox directories for predefined runbook operations
    runtime_cache_dir: Path = BASE_DIR / "runtime_cache"
    runtime_logs_dir: Path = BASE_DIR / "runtime_logs"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
