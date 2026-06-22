from graph.state import AgentState
from logger import get_logger
from schemas.scores import AirportScore, SubScores, WeightedContributions, WeightsUsed

log = get_logger("graph.nodes.scoring")

_BASE_WEIGHTS = {
    "utilization": 0.30,
    "growth": 0.25,
    "delay": 0.25,
    "long_haul": 0.20,
}

# Max realistic YoY growth (%) that maps to a score of 100
_GROWTH_MAX_PCT = 10.0


def _cap(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


def _compute_sub_scores(data: dict) -> tuple[SubScores, list[str]]:
    missing = list(data.get("missing_sources", []))
    available_scores: dict[str, float] = {}

    # Utilization: prefer BTS annual flights/365 as daily departures; fall back to OpenSky.
    # Denominator is declared_hourly_cap × 9 (departure slots only — half of 18h total capacity).
    daily_deps = data["flights_current"] / 365 if data.get("flights_current") else data.get("daily_ops")
    if daily_deps is not None and data.get("declared_hourly_cap"):
        available_scores["utilization"] = _cap((daily_deps / (data["declared_hourly_cap"] * 9)) * 100)

    # Growth: YoY pax growth %, normalized to 0–100 (0–10% → 0–100)
    if data.get("pax_current") and data.get("pax_prior") and data["pax_prior"] > 0:
        growth_pct = (data["pax_current"] / data["pax_prior"] - 1) * 100
        available_scores["growth"] = _cap((growth_pct / _GROWTH_MAX_PCT) * 100)

    # Delay: avg delay minutes as fraction of 1 hour × 100 (higher = worse = more opportunity)
    if data.get("avg_delay_min") is not None:
        available_scores["delay"] = _cap((data["avg_delay_min"] / 60) * 100)

    # Long-haul: ratio already 0–1, scale to 0–100
    if data.get("long_haul_ratio") is not None:
        available_scores["long_haul"] = _cap(data["long_haul_ratio"] * 100)

    sub_scores = SubScores(
        utilization=available_scores.get("utilization"),
        growth=available_scores.get("growth"),
        delay=available_scores.get("delay"),
        long_haul=available_scores.get("long_haul"),
    )
    return sub_scores, missing


def _compute_total(sub_scores: SubScores, available_keys: set[str]) -> tuple[float, WeightsUsed]:
    # Redistribute weights proportionally among available sub-scores
    raw_weights = {k: v for k, v in _BASE_WEIGHTS.items() if k in available_keys}
    total_weight = sum(raw_weights.values())
    normalized = {k: v / total_weight for k, v in raw_weights.items()} if total_weight > 0 else {}

    score_map = {
        "utilization": sub_scores.utilization,
        "growth": sub_scores.growth,
        "delay": sub_scores.delay,
        "long_haul": sub_scores.long_haul,
    }
    total = sum(normalized[k] * score_map[k] for k in normalized if score_map[k] is not None)

    weights_used = WeightsUsed(
        utilization=normalized.get("utilization", 0.0),
        growth=normalized.get("growth", 0.0),
        delay=normalized.get("delay", 0.0),
        long_haul=normalized.get("long_haul", 0.0),
    )
    return round(total, 1), weights_used


def _weighted_contribution(score: float | None, weight: float) -> float | None:
    """Returns score × weight rounded to 1 dp, or None if the sub-score is missing."""
    return round(score * weight, 1) if score is not None else None


def deterministic_scoring(state: AgentState) -> dict:
    raw_data: dict = state.get("raw_data", {})
    existing_scores: dict = state.get("scores", {})
    log.info("scoring: computing scores for airports=%s", list(raw_data.keys()))

    scores: dict = {}
    for iata, data in raw_data.items():
        sub_scores, missing = _compute_sub_scores(data)
        available_keys = {k for k, v in sub_scores.model_dump().items() if v is not None}
        total, weights_used = _compute_total(sub_scores, available_keys)

        weighted_contributions = WeightedContributions(
            utilization=_weighted_contribution(sub_scores.utilization, weights_used.utilization),
            growth=_weighted_contribution(sub_scores.growth, weights_used.growth),
            delay=_weighted_contribution(sub_scores.delay, weights_used.delay),
            long_haul=_weighted_contribution(sub_scores.long_haul, weights_used.long_haul),
        )

        airport_score = AirportScore(
            sub_scores=sub_scores,
            weights_used=weights_used,
            weighted_contributions=weighted_contributions,
            total=total,
            display_score=round(total / 10, 2),
            partial=data.get("partial", False),
            missing_sources=missing,
        )
        scores[iata] = airport_score.model_dump()
        log.info("scoring: %s → %s", iata, airport_score.model_dump())

    log.info("scoring: completed for %d airport(s)", len(scores))
    return {"scores": {**existing_scores, **scores}}
