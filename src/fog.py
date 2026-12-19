"""Kohra's fog engine. Deterministic: no AI decides anything here.

Radiation fog forms on still, clear winter nights when the air cools to its dew point.
Kohra reads that from three hourly numbers per stretch:

  spread = temperature - dew point (deg C), relative humidity (%), wind speed (km/h)

TRIGGER: spread <= 1.0, RH >= 90, wind <= 8, for TRIGGER_HOURS consecutive hours -> fog forms.
HOLD:    once formed, fog is kept while spread <= 2.0, RH >= 85, wind <= 12 (it lifts when
         the air warms or dries, or the wind picks up).
WATCH:   an hour that meets HOLD but has no fog yet is "amber" (fog possible).

Thresholds are Kohra's own, tuned and checked on last winter's airport observations
(see backtest/). They are not an official IMD rule.
"""

import datetime as dt

from route import CRUISE_KMPH, STRETCHES, midpoint_km

TRIGGER = {"spread": 1.0, "rh": 90, "wind": 8}
HOLD = {"spread": 2.0, "rh": 85, "wind": 12}
TRIGGER_HOURS = 2

RED, AMBER, GREEN, UNKNOWN = "red", "amber", "green", "unknown"
_RANK = {GREEN: 0, UNKNOWN: 0, AMBER: 1, RED: 2}


def _meets(spread, rh, wind, limits):
    return spread <= limits["spread"] and rh >= limits["rh"] and wind <= limits["wind"]


def hourly_levels(h, trigger_hours=TRIGGER_HOURS):
    """Turn one stretch's hourly arrays into a list of per-hour levels."""
    out = []
    fog_on = False
    run = 0
    for i, t in enumerate(h["time"]):
        temp, dew = h["temperature_2m"][i], h["dew_point_2m"][i]
        rh, wind = h["relative_humidity_2m"][i], h["wind_speed_10m"][i]
        vis = h.get("visibility", [None] * len(h["time"]))[i]
        if None in (temp, dew, rh, wind):
            out.append({"time": t, "level": UNKNOWN, "spread": None, "rh": rh, "wind": wind, "vis": vis})
            run = 0
            continue
        spread = round(temp - dew, 1)
        run = run + 1 if _meets(spread, rh, wind, TRIGGER) else 0
        holds = _meets(spread, rh, wind, HOLD)
        if run >= trigger_hours:
            fog_on = True
        elif fog_on and not holds:
            fog_on = False
        level = RED if fog_on else (AMBER if holds else GREEN)
        out.append({"time": t, "level": level, "spread": spread, "rh": rh, "wind": wind, "vis": vis})
    return out


def night_grid(hourly_by_stretch):
    """{stretch_id: hourly arrays} -> {stretch_id: [per-hour levels]}"""
    return {sid: hourly_levels(h) for sid, h in hourly_by_stretch.items()}


def fog_night(levels):
    return any(x["level"] == RED for x in levels)


def _level_at(levels, when):
    key = when.replace(minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")
    for x in levels:
        if x["time"] == key:
            return x["level"]
    return UNKNOWN


def trip(grid, departure, speed_kmph=CRUISE_KMPH):
    """When a bus leaving at `departure` (datetime) reaches each stretch, and the level then."""
    legs = []
    for s in STRETCHES:
        arrive = departure + dt.timedelta(hours=midpoint_km(s) / speed_kmph)
        legs.append({
            "id": s["id"], "name": s["name"], "from_km": s["from_km"], "to_km": s["to_km"],
            "arrive": arrive.strftime("%Y-%m-%dT%H:%M"),
            "level": _level_at(grid.get(s["id"], []), arrive),
        })
    return legs


def worst(legs):
    return max((leg["level"] for leg in legs), key=lambda lv: _RANK[lv], default=GREEN)


def advise(grid, departure, speed_kmph=CRUISE_KMPH, search_hours=16):
    """Advice for one departure, plus the earliest departure with no red stretch."""
    legs = trip(grid, departure, speed_kmph)
    red = [leg for leg in legs if leg["level"] == RED]
    amber = [leg for leg in legs if leg["level"] == AMBER]
    any_unknown = any(leg["level"] == UNKNOWN for leg in legs)

    earliest_clear = None
    for step in range(0, search_hours + 1):
        cand = departure + dt.timedelta(hours=step)
        cand_legs = trip(grid, cand, speed_kmph)
        if any(leg["level"] == UNKNOWN for leg in cand_legs):
            break
        if not any(leg["level"] == RED for leg in cand_legs):
            earliest_clear = cand.strftime("%Y-%m-%dT%H:%M")
            break

    if red:
        verdict = "wait"
    elif amber or any_unknown:
        verdict = "caution"
    else:
        verdict = "go"
    return {
        "departure": departure.strftime("%Y-%m-%dT%H:%M"),
        "speed_kmph": speed_kmph,
        "verdict": verdict,
        "legs": legs,
        "red": red,
        "amber": amber,
        "earliest_clear": earliest_clear,
    }
