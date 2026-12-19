from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

API_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "postgresql+psycopg://dokandar@localhost:5432/dokandar"
    uploads_dir: Path = API_DIR / "uploads"
    dashboard_file: Path = API_DIR.parent / "merchant-dashboard" / "index.html"
    max_upload_mb: int = 8

    model_config = SettingsConfigDict(
        env_file=API_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
