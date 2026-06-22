import os

import httpx

from logger import get_logger

log = get_logger("apis.aviationstack")

_BASE_URL = "http://api.aviationstack.com/v1/flights"
_API_KEY = os.getenv("AVIATIONSTACK_API_KEY", "")
_MOCK_MODE = os.getenv("AVIATIONSTACK_MOCK_MODE", "false").lower() == "true"
_TIMEOUT = 10.0

_MOCK_RATIOS = {
    "default": 0.25,
}


async def _mock_long_haul_ratio(iata: str) -> float:
    ratio = _MOCK_RATIOS.get(iata.upper(), _MOCK_RATIOS["default"])
    log.info("aviationstack: %s → %.4f (mock)", iata, ratio)
    return ratio

_WIDE_BODY = {
    "A332", "A333", "A338", "A339", "A342", "A343", "A345", "A346",
    "A350", "A358", "A359", "A35K", "A380", "A388",
    "B747", "B748", "B762", "B763", "B764",
    "B772", "B773", "B77L", "B77W", "B778", "B779",
    "B788", "B789", "B78X",
}


async def get_long_haul_ratio(iata: str) -> float | None:
    if _MOCK_MODE:
        return await _mock_long_haul_ratio(iata)

    if not _API_KEY:
        log.warning("aviationstack: AVIATIONSTACK_API_KEY not set")
        return None

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(
                _BASE_URL,
                params={"access_key": _API_KEY, "dep_iata": iata.upper(), "limit": 100},
            )
            resp.raise_for_status()
            flights = resp.json().get("data", [])

        if not flights:
            log.warning("aviationstack: no flights returned for %s", iata)
            return None

        # Filter out codeshared flights to avoid skewing metrics with duplicated operations
        unique_flights = [
            f for f in flights 
            if f.get("flight", {}).get("codeshared") is None
        ]
        
        if not unique_flights:
            # Fallback to all flights if code-share filtering empties the list entirely
            unique_flights = flights

        # Heuristic 1: Wide-body aircraft type (keeping your original as primary if data exists)
        typed = [f for f in unique_flights if f.get("aircraft") and f["aircraft"].get("iata")]
        if typed:
            wide = sum(1 for f in typed if f["aircraft"]["iata"].upper() in _WIDE_BODY)
            ratio = round(wide / len(typed), 4)
            log.info("aviationstack: %s → %.4f (aircraft type, n=%d)", iata, ratio, len(typed))
            return ratio

        # Heuristic 2: Timezone Diff Proxy (Robust fallback using the provided data)
        # Flights moving across significant time zone changes or to completely different regions
        valid_timezones = [
            f for f in unique_flights
            if f.get("departure", {}).get("timezone") and f.get("arrival", {}).get("timezone")
        ]
        
        if valid_timezones:
            long_haul_count = 0
            for f in valid_timezones:
                dep_tz = f["departure"]["timezone"]
                arr_tz = f["arrival"]["timezone"]
                
                # Check 1: Across different major geographical regions (e.g., America/ vs Asia/ or Europe/)
                dep_region = dep_tz.split("/")[0]
                arr_region = arr_tz.split("/")[0]
                
                if dep_region != arr_region:
                    long_haul_count += 1
                    continue
                
                # Check 2: Same-region transcontinental supplement. The cross-region check above misses
                # US East→West routes (both are "America/"). Explicitly flag East Coast → Pacific departures
                # as long-haul since those span 3–5 h of flight time.
                if dep_tz == "America/New_York" and arr_tz in {"Pacific/Honolulu", "America/Los_Angeles", "America/Vancouver"}:
                    long_haul_count += 1

            ratio = round(long_haul_count / len(valid_timezones), 4)
            log.info("aviationstack: %s → %.4f (timezone routing proxy, n=%d)", iata, ratio, len(valid_timezones))
            return ratio

        log.warning("aviationstack: insufficient data to compute ratio for %s", iata)
        return None

    except Exception as exc:
        log.warning("aviationstack: failed for %s: %s", iata, exc)
        return None