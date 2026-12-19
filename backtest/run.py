"""Score Kohra's fog rule against last winter's observed airport fog.

For each night (18:00 to 10:00 IST), 1 Dec 2025 to 14 Feb 2026:
  observed dense fog  = any airport report between 21:00 and 10:00 with visibility under 200 m
                        (IMD's "dense fog" band)
  Kohra says fog      = fog.hourly_levels() turns red at any hour between 20:00 and 08:00
  forecast says fog   = the weather model's own visibility under 200 m in the same hours

Uses the exact same engine as the app (src/fog.py).
Usage: python3 backtest/run.py   (writes src/fixtures/evidence.json)
"""

import csv
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, HERE)

import fog  # noqa: E402
from fetch_data import START, STATIONS  # noqa: E402

DENSE_M = 200
MILE_M = 1609.34
FIRST_NIGHT = dt.date(2025, 12, 1)
LAST_NIGHT = dt.date(2026, 2, 14)


def night_of(t):
    if t.hour >= 18:
        return t.date()
    if t.hour < 10:
        return t.date() - dt.timedelta(days=1)
    return None


def observed(code):
    worst = {}
    with open(os.path.join(HERE, "data", f"{code}_metar.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["vsby"] in ("M", ""):
                continue
            t = dt.datetime.strptime(r["valid"], "%Y-%m-%d %H:%M")
            k = night_of(t)
            if k is None or not (t.hour >= 21 or t.hour < 10):
                continue
            worst[k] = min(worst.get(k, 1e9), float(r["vsby"]) * MILE_M)
    return worst


def forecast_nights(code):
    with open(os.path.join(HERE, "data", f"{code}_forecast.json"), encoding="utf-8") as f:
        h = json.load(f)
    levels = fog.hourly_levels(h)  # one continuous run, so fog can carry across midnight
    by_night = {}
    for x in levels:
        t = dt.datetime.fromisoformat(x["time"])
        k = night_of(t)
        if k is None or not (t.hour >= 20 or t.hour < 8):
            continue
        n = by_night.setdefault(k, {"kohra": False, "model": False, "hours": 0})
        n["hours"] += 1
        n["kohra"] |= x["level"] == fog.RED
        n["model"] |= x["vis"] is not None and x["vis"] < DENSE_M
    return by_night


def score(pairs):
    hit = sum(1 for o, p in pairs if o and p)
    miss = sum(1 for o, p in pairs if o and not p)
    false_alarm = sum(1 for o, p in pairs if not o and p)
    quiet = sum(1 for o, p in pairs if not o and not p)
    return {"hit": hit, "miss": miss, "false_alarm": false_alarm, "correct_quiet": quiet}


def main():
    out = {
        "period": f"{FIRST_NIGHT} to {LAST_NIGHT} (nights)",
        "dense_fog_m": DENSE_M,
        "rule": {"trigger": fog.TRIGGER, "hold": fog.HOLD, "trigger_hours": fog.TRIGGER_HOURS},
        "sources": {
            "observed": "Airport METAR visibility via Iowa Environmental Mesonet (mesonet.agron.iastate.edu)",
            "forecast": "Open-Meteo Historical Forecast API (best_match)",
        },
        "stations": [],
    }
    for code, st in STATIONS.items():
        obs, fc = observed(code), forecast_nights(code)
        nights = [k for k in sorted(obs) if FIRST_NIGHT <= k <= LAST_NIGHT and fc.get(k, {}).get("hours", 0) >= 10]
        kohra = score([(obs[k] < DENSE_M, fc[k]["kohra"]) for k in nights])
        model = score([(obs[k] < DENSE_M, fc[k]["model"]) for k in nights])
        fa_nights = [obs[k] for k in nights if fc[k]["kohra"] and obs[k] >= DENSE_M]
        out["stations"].append({
            "code": code, "name": st["name"], "nights": len(nights),
            "dense_fog_nights": sum(1 for k in nights if obs[k] < DENSE_M),
            "kohra": kohra, "forecast_visibility": model,
            "false_alarms_with_fog_under_1km": sum(1 for v in fa_nights if v < 1000),
        })
        print(f"{code}: {len(nights)} nights, dense fog on {out['stations'][-1]['dense_fog_nights']}")
        print(f"  Kohra rule:          {kohra}")
        print(f"  forecast visibility: {model}")
        print(f"  Kohra false alarms that still had fog under 1 km: {out['stations'][-1]['false_alarms_with_fog_under_1km']} of {len(fa_nights)}")
    path = os.path.join(ROOT, "src", "fixtures", "evidence.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("wrote", path)


if __name__ == "__main__":
    assert START <= FIRST_NIGHT.isoformat()
    main()
