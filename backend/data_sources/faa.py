import json
import os

_DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "faa_airports.json")

with open(_DATA_PATH) as f:
    _AIRPORTS: dict = json.load(f)


def get_airport(iata: str) -> dict | None:
    return _AIRPORTS.get(iata.upper())
