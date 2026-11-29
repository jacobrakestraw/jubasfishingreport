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
