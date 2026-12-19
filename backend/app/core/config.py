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

    # POS Billing defaults (editable in backend/.env).
    shop_name: str = "StockWise"
    shop_address: str = "Dhaka, Bangladesh"
    shop_phone: str = ""
    vat_default_percent: float = 15.0  # Bangladesh standard VAT; override with VAT_DEFAULT_PERCENT
    # Cashiers may not give more than this share of the gross bill as discount (managers/owner are unlimited).
    cashier_max_discount_percent: float = 10.0
    currency_symbol: str = "৳"

    # Optional SMTP settings for emailed receipts (skipped safely when smtp_host is empty).
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_from_name: str = "StockWise"
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False

    # Demand Forecast defaults.
    forecast_lookback_days: int = 30
    forecast_lead_time_days: int = 7
    forecast_safety_stock_days: int = 3

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host.strip() and (self.smtp_from_email.strip() or self.smtp_user.strip()))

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
