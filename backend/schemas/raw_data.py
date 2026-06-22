from pydantic import BaseModel


class AirportRawData(BaseModel):
    daily_ops: int | None = None
    declared_hourly_cap: int | None = None
    pax_current: int | None = None
    pax_prior: int | None = None
    avg_delay_min: float | None = None
    flights_current: int | None = None
    long_haul_ratio: float | None = None
    partial: bool = False
    missing_sources: list[str] = []
    error: str | None = None
