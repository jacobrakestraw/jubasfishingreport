from datetime import timezone

from ingest.main import load_gauges
from ingest.sources import parse_cdec, parse_params, parse_usgs

CDEC_SAMPLE = [
    {"stationId": "GRL", "durCode": "E", "SENSOR_NUM": 20, "sensorType": "FLOW",
     "date": "2026-11-28 10:00", "obsDate": "2026-11-28 10:00", "value": 2150, "dataFlag": " ", "units": "CFS"},
    {"stationId": "GRL", "durCode": "E", "SENSOR_NUM": 25, "sensorType": "TEMP W",
     "date": "2026-11-28 10:00", "obsDate": "2026-11-28 10:00", "value": 51.8, "dataFlag": " ", "units": "DEG F"},
    {"stationId": "GRL", "durCode": "E", "SENSOR_NUM": 20, "sensorType": "FLOW",
     "date": "2026-11-28 10:15", "obsDate": "2026-11-28 10:15", "value": -9999, "dataFlag": " ", "units": "CFS"},
]

USGS_SAMPLE = {"value": {"timeSeries": [
    {"sourceInfo": {"siteCode": [{"value": "11446500"}]},
     "variable": {"variableCode": [{"value": "00010"}], "noDataValue": -999999.0},
     "values": [{"value": [
         {"value": "11.0", "dateTime": "2026-11-28T10:00:00.000-08:00"},
         {"value": "-999999", "dateTime": "2026-11-28T10:15:00.000-08:00"}]}]},
    {"sourceInfo": {"siteCode": [{"value": "11446500"}]},
     "variable": {"variableCode": [{"value": "00060"}], "noDataValue": -999999.0},
     "values": [{"value": [{"value": "1890", "dateTime": "2026-11-28T10:00:00.000-08:00"}]}]},
]}}


def test_parse_params():
    assert parse_params(["flow:20", "water_temp:25"]) == {"20": "flow", "25": "water_temp"}


def test_cdec_parses_and_skips_missing():
    rows = parse_cdec(CDEC_SAMPLE, parse_params(["flow:20", "water_temp:25"]))
    assert [(r.metric, r.value) for r in rows] == [("flow", 2150.0), ("water_temp", 51.8)]
    assert rows[0].observed_at.utcoffset().total_seconds() == -8 * 3600


def test_usgs_converts_temp_to_f_and_skips_nodata():
    rows = parse_usgs(USGS_SAMPLE, parse_params(["flow:00060", "water_temp:00010"]))
    by_metric = {r.metric: r for r in rows}
    assert len(rows) == 2
    assert by_metric["water_temp"].value == 51.8
    assert by_metric["flow"].value == 1890.0
    assert by_metric["flow"].observed_at.astimezone(timezone.utc).hour == 18


def test_stations_config_loads_and_dedupes():
    gauges = load_gauges()
    keys = [(g["source"], g["id"]) for g in gauges]
    assert len(keys) == len(set(keys))
    assert ("usgs", "11446500") in keys


def test_openmeteo_keeps_past_hours_only():
    from datetime import datetime, timezone
    from ingest.sources import parse_openmeteo
    payload = {"hourly": {
        "time": ["2026-11-28T22:00", "2026-11-28T23:00", "2026-11-29T00:00"],
        "temperature_2m": [55.1, None, 53.0],
        "wind_speed_10m": [4.2, 5.0, 6.1],
    }}
    now = datetime(2026, 11, 28, 23, 30, tzinfo=timezone.utc)
    rows = parse_openmeteo(payload, "lower-american",
                           parse_params(["air_temp:temperature_2m", "wind:wind_speed_10m"]), now=now)
    assert sorted((r.metric, r.value) for r in rows) == [("air_temp", 55.1), ("wind", 4.2), ("wind", 5.0)]
    assert all(r.source == "open-meteo" and r.station_id == "lower-american" for r in rows)


def test_weather_gauges_have_locations():
    for g in load_gauges():
        if g["source"] == "open-meteo":
            assert "lat" in g and "lon" in g
