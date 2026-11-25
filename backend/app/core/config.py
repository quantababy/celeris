
from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):

    APP_NAME: str = "Celeris Control Tower"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    DEBUG: bool = False

    HOST: str = "127.0.0.1"
    PORT: int = 8000

    API_PREFIX: str = "/api/v1"

    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    FORECAST_START: date = date(2026, 11, 1)
    FORECAST_END: date = date(2028, 5, 1)
    FORECAST_HORIZON: int = 19

    RANDOM_SEED: int = 42
    LOG_LEVEL: str = "INFO"

    BASE_DIR: Path = BASE_DIR
    DATA_DIR: Path = BASE_DIR / "data"
    RAW_DIR: Path = BASE_DIR / "data" / "raw"
    PROCESSED_DIR: Path = BASE_DIR / "data" / "processed"

    OUTPUT_DIR: Path = BASE_DIR / "outputs"
    CLEAN_DIR: Path = BASE_DIR / "outputs" / "clean"
    FEATURES_DIR: Path = BASE_DIR / "outputs" / "features"
    FORECASTS_DIR: Path = BASE_DIR / "outputs" / "forecasts"
    REPORTS_DIR: Path = BASE_DIR / "outputs" / "reports"
    MODELS_DIR: Path = BASE_DIR / "outputs" / "models"

    LOG_DIR: Path = BASE_DIR / "logs"

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
