from pydantic import BaseModel, Field


class DateRange(BaseModel):
    start_year: int = 2022
    end_year: int = 2024


class FetchSpec(BaseModel):
    airports: list[str] = Field(description="IATA airport codes to analyze")
    metrics: list[str] = Field(default_factory=lambda: ["all"])
    date_range: DateRange = Field(default_factory=DateRange)
