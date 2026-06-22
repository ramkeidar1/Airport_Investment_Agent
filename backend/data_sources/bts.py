import os
import pandas as pd

_DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "bts_t100.csv")

_df = pd.read_csv(_DATA_PATH)

def get_bts_data(iata: str, start_year: int, end_year: int) -> dict:
    rows = _df[(_df["ORIGIN"] == iata.upper()) & (_df["YEAR"].between(start_year, end_year))]
    if rows.empty:
        return {}

    current = rows[rows["YEAR"] == end_year]
    prior = rows[rows["YEAR"] == (end_year - 1)]

    pax_current = int(current["PASSENGERS"].iloc[0]) if not current.empty else None
    pax_prior = int(prior["PASSENGERS"].iloc[0]) if not prior.empty else None
    avg_delay = float(current["AVG_DELAY_MIN"].iloc[0]) if not current.empty else None
    flights_current = int(current["FLIGHTS"].iloc[0]) if not current.empty else None

    return {
        "pax_current": pax_current,
        "pax_prior": pax_prior,
        "avg_delay_min": avg_delay,
        "flights_current": flights_current,
    }
