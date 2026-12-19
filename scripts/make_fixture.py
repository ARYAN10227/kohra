"""Record a night of real historical forecast data as a replay fixture.

Usage: python3 scripts/make_fixture.py 2025-12-15
Writes src/fixtures/replay_<date>.json covering 18:00 on <date> to 12:00 the next day (IST).
"""

import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from route import ROUTE_ID, STRETCHES  # noqa: E402
from weather import fetch_hourly  # noqa: E402


def main(night):
    start = dt.date.fromisoformat(night)
    end = start + dt.timedelta(days=1)
    hourly = fetch_hourly(STRETCHES, start.isoformat(), end.isoformat(), historical=True)
    first, last = f"{start}T18:00", f"{end}T12:00"
    trimmed = {}
    for sid, h in hourly.items():
        keep = [i for i, t in enumerate(h["time"]) if first <= t <= last]
        trimmed[sid] = {k: [v[i] for i in keep] for k, v in h.items()}
    out = {
        "route": ROUTE_ID,
        "night": night,
        "source": "Open-Meteo Historical Forecast API (best_match), recorded during Winter Hacks",
        "hourly": trimmed,
    }
    path = os.path.join(ROOT, "src", "fixtures", f"replay_{night}.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("wrote", path)


if __name__ == "__main__":
    main(sys.argv[1])
