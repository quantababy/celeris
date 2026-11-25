
from datetime import date, datetime

from pydantic import BaseModel


class DatasetStatus(BaseModel):
    expected: int
    found: int
    files: list[str]
    ready: bool


class ForecastWindow(BaseModel):
    start: date
    end: date
    horizon_months: int


class HealthResponse(BaseModel):
    service: str
    version: str
    status: str
    environment: str
    timestamp: datetime
    datasets: DatasetStatus
    forecast_window: ForecastWindow
