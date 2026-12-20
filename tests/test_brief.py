import datetime as dt
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import brief  # noqa: E402
import fog  # noqa: E402


def crash_night_advice(depart):
    with open(os.path.join(ROOT, "src", "fixtures", "replay_2025-12-15.json"), encoding="utf-8") as f:
        grid = fog.night_grid(json.load(f)["hourly"])
    return fog.advise(grid, depart)


class FakeBedrock:
    def __init__(self, reply=None, error=None):
        self.reply, self.error = reply, error

    def converse(self, **kwargs):
        if self.error:
            raise self.error
        return {"output": {"message": {"content": [{"text": self.reply}]}}}


class BriefTests(unittest.TestCase):
    def setUp(self):
        self.wait = crash_night_advice(dt.datetime(2025, 12, 15, 22, 0))

    def test_hindi_template_has_the_facts(self):
        text = brief.template(self.wait, "hi")
        for part in ["22:00", "मथुरा", "बलदेव", "आगरा", "100–165", "07:00"]:
            self.assertIn(part, text)

    def test_one_foggy_stretch_gives_one_time_not_a_range(self):
        advice = dict(self.wait)
        advice["red"] = advice["red"][:1]
        t = advice["red"][0]["arrive"][11:16]
        en, hi = brief.template(advice, "en"), brief.template(advice, "hi")
        self.assertIn(f"at about {t}.", en)
        self.assertNotIn("between", en)
        self.assertIn(f"लगभग {t} बजे घना", hi)
        self.assertNotIn("के बीच", hi)

    def test_several_foggy_stretches_give_a_range(self):
        self.assertIn("between about 23:50 and 00:32", brief.template(self.wait, "en"))

    def test_blocked_account_gets_one_plain_reason(self):
        class AccessDeniedException(Exception): pass
        class ValidationException(Exception): pass
        for exc in (AccessDeniedException("no"), ValidationException("Operation not allowed")):
            self.assertTrue(brief.bedrock_unavailable(exc).startswith("Bedrock not enabled on this AWS account"))
        self.assertEqual(brief.bedrock_unavailable(TimeoutError()), "Bedrock unavailable (TimeoutError)")

    def test_template_passes_its_own_check(self):
        for lang in ("hi", "en"):
            self.assertIsNone(brief.check(brief.template(self.wait, lang), self.wait, lang))

    def test_invented_speed_is_rejected(self):
        text = brief.template(self.wait, "en") + " Keep below 40 km/h."
        self.assertIn("40", brief.check(text, self.wait, "en"))

    def test_changed_time_is_rejected(self):
        text = brief.template(self.wait, "en").replace("07:00", "06:00")
        self.assertIsNotNone(brief.check(text, self.wait, "en"))

    def test_devanagari_digits_are_checked_too(self):
        text = brief.template(self.wait, "hi") + " ४० किमी/घंटा से कम चलें।"
        self.assertIsNotNone(brief.check(text, self.wait, "hi"))

    def test_bedrock_failure_falls_back_to_template(self):
        text, source, reason = brief.word_with_bedrock(FakeBedrock(error=TimeoutError()), "m", self.wait, "hi")
        self.assertEqual(source, "template")
        self.assertEqual(text, brief.template(self.wait, "hi"))
        self.assertIn("TimeoutError", reason)

    def test_good_bedrock_text_is_used(self):
        good = brief.template(self.wait, "en").replace("Fog warning.", "Driver, a fog warning for tonight.")
        text, source, reason = brief.word_with_bedrock(FakeBedrock(reply=good), "m", self.wait, "en")
        self.assertEqual((source, reason), ("bedrock", None))


if __name__ == "__main__":
    unittest.main()
