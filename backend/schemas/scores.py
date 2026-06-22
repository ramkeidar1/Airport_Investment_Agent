from pydantic import BaseModel


class SubScores(BaseModel):
    utilization: float | None = None
    growth: float | None = None
    delay: float | None = None
    long_haul: float | None = None


class WeightsUsed(BaseModel):
    utilization: float
    growth: float
    delay: float
    long_haul: float


class WeightedContributions(BaseModel):
    utilization: float | None = None
    growth: float | None = None
    delay: float | None = None
    long_haul: float | None = None


class AirportScore(BaseModel):
    sub_scores: SubScores
    weights_used: WeightsUsed
    weighted_contributions: WeightedContributions
    total: float
    display_score: float
    partial: bool = False
    missing_sources: list[str] = []
