import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import fog  # noqa: E402


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "src", "fixtures", "evidence.json"), encoding="utf-8") as f:
            self.ev = json.load(f)

    def test_evidence_was_made_with_the_current_rule(self):
        rule = self.ev["rule"]
        self.assertEqual(rule["trigger"], fog.TRIGGER)
        self.assertEqual(rule["hold"], fog.HOLD)
        self.assertEqual(rule["trigger_hours"], fog.TRIGGER_HOURS)

    def test_counts_add_up(self):
        for s in self.ev["stations"]:
            for key in ("kohra", "forecast_visibility"):
                c = s[key]
                self.assertEqual(sum(c.values()), s["nights"])
                self.assertEqual(c["hit"] + c["miss"], s["dense_fog_nights"])


if __name__ == "__main__":
    unittest.main()
