"""Fetch and normalize readings from CDEC and USGS.

Every fetcher returns a list of Reading tuples so the rest of the pipeline
doesn't care where the data came from.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import NamedTuple

import requests

# CDEC reports times in Pacific Standard Time all year (no daylight saving).
CDEC_TZ = timezone(timedelta(hours=-8))
MISSING = {-9999, -9998, -9997}

CDEC_URL = "https://cdec.water.ca.gov/dynamicapp/req/JSONDataServlet"
USGS_URL = "https://waterservices.usgs.gov/nwis/iv/"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

RETRY_SLEEP = 5  # seconds; multiplied by the attempt number

UNITS = {
    "flow": "cfs", "release": "cfs", "water_temp": "F",
    "air_temp": "F", "wind": "mph", "gust": "mph", "precip": "in", "pressure": "hPa",
}


class Reading(NamedTuple):
    source: str
    station_id: str
    metric: str
    observed_at: datetime
    value: float
    unit: str


def parse_params(params: list[str]) -> dict[str, str]:
    """['flow:20', 'water_temp:25'] -> {'20': 'flow', '25': 'water_temp'}"""
    out = {}
    for p in params:
        metric, code = p.split(":", 1)
        out[str(code)] = metric
    return out


# ---------- CDEC ----------

def fetch_cdec(station_id: str, params: list[str], days: int = 2, session=requests, **_) -> list[Reading]:
    codes = parse_params(params)
    today = datetime.now(CDEC_TZ).date()
    start = today - timedelta(days=days)
    end = today + timedelta(days=1)  # CDEC's End is exclusive of the day's readings
    # CDEC sometimes returns an empty list or an error under light load,
    # so each duration gets a few tries with a growing pause.
    for attempt in range(3):
        if attempt:
            time.sleep(RETRY_SLEEP * attempt)
        # Event (~15 min) data first; some stations only report hourly or daily.
        for dur in ("E", "H", "D"):
            try:
                resp = session.get(
                    CDEC_URL,
                    params={
                        "Stations": station_id,
                        "SensorNums": ",".join(codes),
                        "dur_code": dur,
                        "Start": start.isoformat(),
                        "End": end.isoformat(),
                    },
                    timeout=30,
                )
                resp.raise_for_status()
                readings = parse_cdec(resp.json(), codes)
            except (requests.RequestException, ValueError):
                readings = []
            if readings:
                return readings
    return []


def parse_cdec(rows: list[dict], codes: dict[str, str]) -> list[Reading]:
    out = []
    for r in rows:
        metric = codes.get(str(r.get("SENSOR_NUM")))
        value = r.get("value")
        if metric is None or value is None or value in MISSING:
            continue
        observed = datetime.strptime(r["obsDate"], "%Y-%m-%d %H:%M").replace(tzinfo=CDEC_TZ)
        out.append(Reading("cdec", r["stationId"], metric, observed, float(value), UNITS[metric]))
    return out


# ---------- USGS ----------

def fetch_usgs(station_id: str, params: list[str], days: int = 2, session=requests, **_) -> list[Reading]:
    codes = parse_params(params)
    resp = session.get(
        USGS_URL,
        params={
            "format": "json",
            "sites": station_id,
            "parameterCd": ",".join(codes),
            "period": f"P{days}D",
            "siteStatus": "all",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return parse_usgs(resp.json(), codes)


def parse_usgs(payload: dict, codes: dict[str, str]) -> list[Reading]:
    out = []
    for series in payload.get("value", {}).get("timeSeries", []):
        site = series["sourceInfo"]["siteCode"][0]["value"]
        param = series["variable"]["variableCode"][0]["value"]
        metric = codes.get(param)
        if metric is None:
            continue
        no_data = series["variable"].get("noDataValue")
        for block in series.get("values", []):
            for v in block.get("value", []):
                raw = float(v["value"])
                if raw == no_data:
                    continue
                if param == "00010":  # USGS water temp is Celsius
                    raw = raw * 9 / 5 + 32
                observed = datetime.fromisoformat(v["dateTime"])
                out.append(Reading("usgs", site, metric, observed, round(raw, 2), UNITS[metric]))
    return out


# ---------- Open-Meteo (weather) ----------

def fetch_openmeteo(station_id: str, params: list[str], days: int = 2, session=requests,
                    lat: float | None = None, lon: float | None = None, **_) -> list[Reading]:
    """Hourly weather at a point. station_id is the river slug the point belongs to."""
    if lat is None or lon is None:
        raise ValueError("open-meteo gauge needs lat and lon")
    codes = parse_params(params)
    resp = session.get(
        OPEN_METEO_URL,
        params={
            "latitude": lat,
            "longitude": lon,
            "hourly": ",".join(codes),
            "past_days": days,
            "forecast_days": 1,
            "temperature_unit": "fahrenheit",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timezone": "UTC",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return parse_openmeteo(resp.json(), station_id, codes)


def parse_openmeteo(payload: dict, station_id: str, codes: dict[str, str],
                    now: datetime | None = None) -> list[Reading]:
    """Keep only hours up to now: forecasts are not observations."""
    now = now or datetime.now(timezone.utc)
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])
    out = []
    for code, metric in codes.items():
        for t, v in zip(times, hourly.get(code, [])):
            if v is None:
                continue
            observed = datetime.fromisoformat(t).replace(tzinfo=timezone.utc)
            if observed > now:
                continue
            out.append(Reading("open-meteo", station_id, metric, observed, float(v), UNITS[metric]))
    return out


FETCHERS = {"cdec": fetch_cdec, "usgs": fetch_usgs, "open-meteo": fetch_openmeteo}
