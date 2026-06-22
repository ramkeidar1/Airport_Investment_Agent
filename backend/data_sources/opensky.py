import json
import os
import time

import httpx

from logger import get_logger

log = get_logger("apis.opensky")

_BASE_URL = "https://opensky-network.org/api/flights/departure"
_TOKEN_URL = "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token"
_TIMEOUT = 10.0

_raw = os.getenv("OPENSKY_CREDENTIALS", "{}")
_creds: dict = json.loads(_raw)
_CLIENT_ID: str = _creds.get("clientId", "")
_CLIENT_SECRET: str = _creds.get("clientSecret", "")

_token_cache: dict = {"access_token": None, "expires_at": 0}


async def _get_token(client: httpx.AsyncClient) -> str | None:
    if _token_cache["access_token"] and time.time() < _token_cache["expires_at"] - 30:
        return _token_cache["access_token"]

    if not _CLIENT_ID or not _CLIENT_SECRET:
        return None

    try:
        resp = await client.post(
            _TOKEN_URL,
            data={
                "grant_type": "client_credentials",
                "client_id": _CLIENT_ID,
                "client_secret": _CLIENT_SECRET,
            },
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        _token_cache["access_token"] = data["access_token"]
        _token_cache["expires_at"] = time.time() + data.get("expires_in", 3600)
        log.debug("opensky: token refreshed, expires_in=%ds", data.get("expires_in"))
        return _token_cache["access_token"]
    except Exception as exc:
        log.warning("opensky: token fetch failed: %s", exc)
        return None


async def get_daily_ops(icao: str) -> int | None:
    now = int(time.time())
    yesterday = now - 86400

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            token = await _get_token(client)
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            resp = await client.get(
                _BASE_URL,
                params={"airport": icao, "begin": yesterday, "end": now},
                headers=headers,
            )
            resp.raise_for_status()
            flights = resp.json()
            count = len(flights) if isinstance(flights, list) else 0
            log.info("opensky: %s → %d ops in last 24h", icao, count)
            return count
    except Exception as exc:
        log.warning("opensky: failed for %s: %s", icao, exc)
        return None

