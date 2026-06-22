
def covered_metrics(airport_data: dict) -> set[str]:
    """Return the set of metric names already populated in airport_data.

    A metric is "covered" only when all fields required to compute its sub-score
    are non-None. Notably, "growth" requires both pax_current and pax_prior.
    """
    covered = set()
    if airport_data.get("declared_hourly_cap") or airport_data.get("daily_ops"):
        covered.add("utilization")
    if airport_data.get("pax_current") and airport_data.get("pax_prior"):
        covered.add("growth")
    if airport_data.get("avg_delay_min") is not None:
        covered.add("delay")
    if airport_data.get("long_haul_ratio") is not None:
        covered.add("long_haul")
    return covered
