import asyncio

from data_sources.aviationstack import get_long_haul_ratio
from data_sources.bts import get_bts_data
from data_sources.faa import get_airport
from data_sources.opensky import get_daily_ops
from graph.state import AgentState
from graph.utils import covered_metrics
from logger import get_logger
from schemas.raw_data import AirportRawData

log = get_logger("graph.nodes.aviation")


async def fetch_airport_data(
    iata: str,
    date_range: dict,
    metrics: list[str],
    existing: dict,
) -> AirportRawData:
    """Fetch and merge aviation data for a single airport.

    Two-stage strategy:
      1. Decide which sources are needed based on requested metrics and which
         fields are already present in `existing` (prior turn's data).
      2. Fetch only the missing sources in parallel, then merge with existing.

    Returns an AirportRawData where partial=True if any required source failed.
    """
    fetch_all = "all" in metrics
    already_covered = covered_metrics(existing)

    need_faa = (fetch_all or "utilization" in metrics) and "utilization" not in already_covered
    need_bts = (fetch_all or any(m in metrics for m in ("utilization", "growth", "delay"))) and \
               not {"growth", "delay"}.issubset(already_covered)
    need_opensky = (fetch_all or "utilization" in metrics) and "utilization" not in already_covered
    need_long_haul = (fetch_all or "long_haul" in metrics) and "long_haul" not in already_covered

    log.debug(
        "aviation: %s need_faa=%s need_bts=%s need_opensky=%s need_long_haul=%s",
        iata, need_faa, need_bts, need_opensky, need_long_haul,
    )

    faa = get_airport(iata) if need_faa else None
    bts = await asyncio.to_thread(get_bts_data, iata, date_range["start_year"], date_range["end_year"]) if need_bts else {}

    # ICAO code is only used as the OpenSky lookup key; it is not stored in AirportRawData.
    icao = faa["icao"] if faa else existing.get("icao")
    ops, long_haul = await asyncio.gather(
        get_daily_ops(icao) if (need_opensky and icao) else asyncio.sleep(0, result=None),
        get_long_haul_ratio(iata) if need_long_haul else asyncio.sleep(0, result=None),
    )

    missing = list(existing.get("missing_sources", []))
    if need_faa and faa is None:
        missing.append("faa")
    if need_bts and not bts:
        missing.append("bts")
    if need_opensky and ops is None:
        missing.append("opensky")
    if need_long_haul and long_haul is None:
        missing.append("aviationstack")

    # Merge: start from existing, overwrite with any newly fetched fields
    merged = {
        "daily_ops": ops if need_opensky else existing.get("daily_ops"),
        "declared_hourly_cap": faa["declared_hourly_cap"] if faa else existing.get("declared_hourly_cap"),
        "pax_current": bts.get("pax_current") if need_bts else existing.get("pax_current"),
        "pax_prior": bts.get("pax_prior") if need_bts else existing.get("pax_prior"),
        "avg_delay_min": bts.get("avg_delay_min") if need_bts else existing.get("avg_delay_min"),
        "flights_current": bts.get("flights_current") if need_bts else existing.get("flights_current"),
        "long_haul_ratio": long_haul if need_long_haul else existing.get("long_haul_ratio"),
        "missing_sources": list(set(missing)),
    }
    merged["partial"] = bool(merged["missing_sources"])

    return AirportRawData(**merged)


async def aviation(state: AgentState) -> dict:
    fetch_spec = state.get("fetch_spec", {})
    airports = fetch_spec.get("airports", [])
    date_range = fetch_spec.get("date_range", {"start_year": 2022, "end_year": 2024})
    metrics = fetch_spec.get("metrics", ["all"])
    existing_raw = state.get("raw_data", {})

    log.info("aviation: checking data for airports=%s metrics=%s", airports, metrics)

    results = await asyncio.gather(
        *[fetch_airport_data(iata, date_range, metrics, existing_raw.get(iata, {}))
          for iata in airports],
        return_exceptions=True,
    )

    raw_data = {}
    for iata, result in zip(airports, results):
        if isinstance(result, Exception):
            log.error("aviation: failed for %s: %s", iata, result)
            raw_data[iata] = AirportRawData(partial=True, missing_sources=["all"], error=str(result)).model_dump()
        else:
            raw_data[iata] = result.model_dump()

    for iata, data in raw_data.items():
        log.info("aviation: %s → %s", iata, data)
    log.info("aviation: completed for %d airport(s)", len(raw_data))
    return {"raw_data": {**existing_raw, **raw_data}}
