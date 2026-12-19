"""Fetch hourly weather for the route's stretches from Open-Meteo (no API key)."""

import json
import time
import urllib.error
import urllib.parse
import urllib.request

VARIABLES = ["temperature_2m", "dew_point_2m", "relative_humidity_2m", "wind_speed_10m", "visibility"]

LIVE_URL = "https://api.open-meteo.com/v1/forecast"
HISTORICAL_URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"


def fetch_hourly(stretches, start_date, end_date, historical=False, timeout=20):
    """Return {stretch_id: {"time": [...], <variable>: [...]}} in IST.

    start_date and end_date are YYYY-MM-DD strings (inclusive).
    """
    params = {
        "latitude": ",".join(str(s["lat"]) for s in stretches),
        "longitude": ",".join(str(s["lon"]) for s in stretches),
        "hourly": ",".join(VARIABLES),
        "timezone": "Asia/Kolkata",
        "start_date": start_date,
        "end_date": end_date,
    }
    url = (HISTORICAL_URL if historical else LIVE_URL) + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "kohra-hackathon/0.1"})
    payload = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.load(resp)
            break
        except urllib.error.HTTPError as exc:
            if exc.code < 500 or attempt == 2:
                raise
            time.sleep(1.5 * (attempt + 1))
    if isinstance(payload, dict):
        payload = [payload]
    if len(payload) != len(stretches):
        raise ValueError(f"expected {len(stretches)} locations, got {len(payload)}")
    return {s["id"]: loc["hourly"] for s, loc in zip(stretches, payload)}
