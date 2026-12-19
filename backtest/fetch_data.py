"""Download last winter's data for the backtest into backtest/data/.

- Observed visibility (METAR) at Delhi (VIDP) and Lucknow (VILK) airports, from the
  Iowa Environmental Mesonet ASOS/AWOS archive.
- Open-Meteo historical forecasts for the same points.

Usage: python3 backtest/fetch_data.py
"""

import json
import os
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from weather import HISTORICAL_URL, VARIABLES  # noqa: E402

STATIONS = {
    "VIDP": {"name": "Delhi (IGI airport)", "lat": 28.5667, "lon": 77.1167},
    "VILK": {"name": "Lucknow (Amausi airport)", "lat": 26.7606, "lon": 80.8893},
}
START, END = "2025-11-30", "2026-02-15"
UA = {"User-Agent": "kohra-hackathon-backtest/0.1"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def main():
    os.makedirs(DATA, exist_ok=True)
    for code, st in STATIONS.items():
        y1, m1, d1 = START.split("-")
        y2, m2, d2 = END.split("-")
        q = urllib.parse.urlencode([
            ("station", code), ("data", "vsby"), ("tz", "Asia/Kolkata"), ("format", "onlycomma"),
            ("latlon", "no"), ("missing", "M"), ("report_type", "3"), ("report_type", "4"),
            ("year1", y1), ("month1", m1), ("day1", d1), ("year2", y2), ("month2", m2), ("day2", d2),
        ])
        obs = get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?" + q)
        with open(os.path.join(DATA, f"{code}_metar.csv"), "wb") as f:
            f.write(obs)
        q = urllib.parse.urlencode({
            "latitude": st["lat"], "longitude": st["lon"], "hourly": ",".join(VARIABLES),
            "timezone": "Asia/Kolkata", "start_date": START, "end_date": END,
        })
        fc = json.loads(get(HISTORICAL_URL + "?" + q))
        with open(os.path.join(DATA, f"{code}_forecast.json"), "w", encoding="utf-8") as f:
            json.dump(fc["hourly"], f)
        print(code, "ok", len(obs.splitlines()) - 1, "observations,", len(fc["hourly"]["time"]), "forecast hours")


if __name__ == "__main__":
    main()
