import datetime as dt
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import fog  # noqa: E402


def load(night):
    with open(os.path.join(ROOT, "src", "fixtures", f"replay_{night}.json"), encoding="utf-8") as f:
        return json.load(f)["hourly"]


def hours(rows):
    """rows: (spread, rh, wind) per hour, starting 2025-01-01T20:00."""
    base = dt.datetime(2025, 1, 1, 20)
    h = {k: [] for k in ["time", "temperature_2m", "dew_point_2m", "relative_humidity_2m", "wind_speed_10m"]}
    for i, (spread, rh, wind) in enumerate(rows):
        h["time"].append((base + dt.timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M"))
        h["temperature_2m"].append(10.0 + spread)
        h["dew_point_2m"].append(10.0)
        h["relative_humidity_2m"].append(rh)
        h["wind_speed_10m"].append(wind)
    return h


class RuleTests(unittest.TestCase):
    def test_one_humid_hour_is_only_amber(self):
        levels = fog.hourly_levels(hours([(0.8, 95, 3), (3.0, 70, 5)]))
        self.assertEqual([x["level"] for x in levels], ["amber", "green"])

    def test_two_trigger_hours_form_fog_and_it_holds(self):
        levels = fog.hourly_levels(hours([(0.8, 95, 3), (0.9, 94, 4), (1.6, 88, 9), (2.5, 80, 6)]))
        self.assertEqual([x["level"] for x in levels], ["amber", "red", "red", "green"])

    def test_wind_stops_fog_forming(self):
        levels = fog.hourly_levels(hours([(0.5, 96, 15), (0.5, 96, 15)]))
        self.assertNotIn("red", [x["level"] for x in levels])

    def test_missing_data_is_unknown_not_green(self):
        h = hours([(0.8, 95, 3)])
        h["dew_point_2m"][0] = None
        self.assertEqual(fog.hourly_levels(h)[0]["level"], "unknown")


class CrashNightReplay(unittest.TestCase):
    """15-16 Dec 2025: fog pile-up near Baldev (stretch S7) at about 04:30."""

    def setUp(self):
        self.grid = fog.night_grid(load("2025-12-15"))

    def level(self, sid, when):
        return next(x["level"] for x in self.grid[sid] if x["time"] == when)

    def test_baldev_red_by_22_and_at_crash_hour(self):
        self.assertEqual(self.level("S7", "2025-12-15T22:00"), "red")
        self.assertEqual(self.level("S7", "2025-12-16T04:00"), "red")

    def test_forecast_visibility_said_clear(self):
        vis = next(x["vis"] for x in self.grid["S7"] if x["time"] == "2025-12-16T04:00")
        self.assertGreater(vis, 5000)

    def test_departing_22_is_wait_and_names_baldev(self):
        advice = fog.advise(self.grid, dt.datetime(2025, 12, 15, 22, 0))
        self.assertEqual(advice["verdict"], "wait")
        self.assertIn("S7", [leg["id"] for leg in advice["red"]])
        # A 07:00 bus reaches Mathura (S6) at about 08:50, after the fog lifts.
        self.assertEqual(advice["earliest_clear"], "2025-12-16T07:00")


if __name__ == "__main__":
    unittest.main()
