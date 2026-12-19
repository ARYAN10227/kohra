"""Smoke test of the exact path a judge sees in the video, through the Lambda handler."""

import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import app  # noqa: E402


def get(path, **q):
    res = app.handler({"rawPath": path, "queryStringParameters": q or None}, None)
    body = res["body"]
    return res["statusCode"], (json.loads(body) if "json" in res["headers"]["content-type"] else body)


class DemoPath(unittest.TestCase):
    def test_page_loads(self):
        status, html = get("/")
        self.assertEqual(status, 200)
        self.assertIn("Kohra", html)

    def test_replay_list_includes_crash_night(self):
        status, body = get("/api/nights")
        self.assertEqual(status, 200)
        self.assertIn("2025-12-15", body["replays"])

    def test_crash_night_22_00_says_wait_with_event_marker(self):
        status, plan = get("/api/plan", mode="replay", night="2025-12-15", depart="22:00")
        self.assertEqual(status, 200)
        self.assertEqual(plan["advice"]["verdict"], "wait")
        self.assertEqual(plan["event"]["stretch"], "S7")
        self.assertGreater(plan["rows"][6]["forecast_min_vis_m"], 5000)

    def test_hindi_brief_works_without_aws(self):
        status, b = get("/api/brief", mode="replay", night="2025-12-15", depart="22:00", lang="hi")
        self.assertEqual(status, 200)
        self.assertIn("बलदेव", b["text"])
        self.assertEqual(b["source"], "template")

    def test_evidence_panel_data(self):
        status, ev = get("/api/evidence")
        self.assertEqual(status, 200)
        self.assertEqual(len(ev["stations"]), 2)


if __name__ == "__main__":
    unittest.main()
