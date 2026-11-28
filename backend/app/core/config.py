"""Application settings, read from backend/.env (MVC: infrastructure)."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_name: str = "stockwise"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Sign-in tokens. Leave SECRET_KEY empty to let StockWise generate one and keep
    # it in backend/.secret_key (set it in .env to share one key across servers).
    secret_key: str = ""
    token_ttl_minutes: int = 60 * 24 * 7

    @property
    def database_url(self) -> URL:
        # URL.create escapes special characters (e.g. '@' in the password) safely.
        return URL.create(
            "mysql+pymysql",
            username=self.db_user.strip(),
            password=self.db_password.strip(),
            host=self.db_host.strip(),
            port=self.db_port,
            database=self.db_name.strip(),
            query={"charset": "utf8mb4"},
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
