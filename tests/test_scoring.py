import unittest

from server import recommendations, scoring


def answers(**over):
    base = {
        "mood": 3, "exam": "bu_hafta", "workload": 2, "grades": 3, "self": 3,
        "family": 3, "sleep": "idare", "hope": "biraz",
    }
    base.update(over)
    return base


CALM = answers(mood=5, exam="yok", workload=1, grades=1, self=1, family=1, sleep="dinlenmis", hope="hic")
MAX = answers(mood=1, exam="yarin", workload=4, grades=5, self=5, family=5, sleep="yorgun", hope="cok")


class WeightsTest(unittest.TestCase):
    def test_weights_sum_to_one(self):
        total = sum(q["weight"] for q in scoring.QUESTIONS)
        self.assertAlmostEqual(total, 1.0, places=6)

    def test_every_scored_option_has_stress_in_range(self):
        for q in scoring.QUESTIONS:
            for o in q["options"]:
                if q["weight"] > 0:
                    self.assertTrue(0.0 <= o["stress"] <= 1.0, (q["id"], o))


class ScoreTest(unittest.TestCase):
    def test_calm_is_zero_and_low(self):
        r = scoring.score_answers(scoring.validate_answers(CALM))
        self.assertEqual(r["score"], 0)
        self.assertEqual(r["level"], "dusuk")
        self.assertFalse(r["risk"])
        self.assertEqual(r["areas"], [])

    def test_max_is_hundred_and_risk(self):
        r = scoring.score_answers(scoring.validate_answers(MAX))
        self.assertEqual(r["score"], 100)
        self.assertEqual(r["level"], "cok_yuksek")
        self.assertTrue(r["risk"])

    def test_level_boundaries(self):
        self.assertEqual(scoring.level_for(29), "dusuk")
        self.assertEqual(scoring.level_for(30), "orta")
        self.assertEqual(scoring.level_for(54), "orta")
        self.assertEqual(scoring.level_for(55), "yuksek")
        self.assertEqual(scoring.level_for(74), "yuksek")
        self.assertEqual(scoring.level_for(75), "cok_yuksek")

    def test_middle_answers(self):
        r = scoring.score_answers(scoring.validate_answers(answers()))
        # 0.15*.5 + .10*.6 + .15*.33 + .15*.5 + .12*.5 + .13*.5 + .08*.5 + .12*.33 = 0.4646
        self.assertEqual(r["score"], 46)
        self.assertEqual(r["level"], "orta")

    def test_hope_oldukca_only_risky_when_very_high(self):
        mid = scoring.score_answers(scoring.validate_answers(answers(hope="oldukca")))
        self.assertFalse(mid["risk"])
        high = scoring.score_answers(scoring.validate_answers(
            {**MAX, "hope": "oldukca"}))
        self.assertEqual(high["level"], "cok_yuksek")
        self.assertTrue(high["risk"])

    def test_hope_cok_always_risky(self):
        r = scoring.score_answers(scoring.validate_answers({**CALM, "hope": "cok"}))
        self.assertTrue(r["risk"])

    def test_areas_exclude_hope_and_are_sorted(self):
        r = scoring.score_answers(scoring.validate_answers(
            {**CALM, "exam": "yarin", "workload": 4, "hope": "cok"}))
        self.assertEqual(r["areas"], ["workload", "exam"])
        self.assertNotIn("hope", r["areas"])


class ValidationTest(unittest.TestCase):
    def test_missing_required(self):
        bad = dict(CALM)
        del bad["sleep"]
        with self.assertRaises(scoring.AnswerError):
            scoring.validate_answers(bad)

    def test_invalid_value(self):
        with self.assertRaises(scoring.AnswerError):
            scoring.validate_answers({**CALM, "mood": 9})
        with self.assertRaises(scoring.AnswerError):
            scoring.validate_answers({**CALM, "exam": "belki"})

    def test_numeric_strings_accepted(self):
        clean = scoring.validate_answers({**CALM, "mood": "4"})
        self.assertEqual(clean["mood"], 4)

    def test_optional_question(self):
        clean = scoring.validate_answers({**CALM, "family_yesterday": "destekleyici"})
        self.assertEqual(clean["family_yesterday"], "destekleyici")
        self.assertNotIn("family_yesterday", scoring.validate_answers(CALM))

    def test_unknown_keys_dropped(self):
        clean = scoring.validate_answers({**CALM, "hack": "<script>"})
        self.assertNotIn("hack", clean)

    def test_not_a_dict(self):
        with self.assertRaises(scoring.AnswerError):
            scoring.validate_answers(["x"])


class BaselineTest(unittest.TestCase):
    def test_not_enough_data(self):
        self.assertEqual(scoring.compare_to_baseline(50, [40, 40])["status"], "yetersiz")

    def test_higher_lower_normal(self):
        prev = [40, 42, 38, 41, 39]
        self.assertEqual(scoring.compare_to_baseline(55, prev)["status"], "yuksek")
        self.assertEqual(scoring.compare_to_baseline(25, prev)["status"], "dusuk")
        self.assertEqual(scoring.compare_to_baseline(45, prev)["status"], "normal")

    def test_uses_sd_when_larger(self):
        prev = [10, 70, 10, 70, 10, 70]  # sd = 30
        self.assertEqual(scoring.compare_to_baseline(60, prev)["status"], "normal")
        self.assertEqual(scoring.compare_to_baseline(75, prev)["status"], "yuksek")


class RecommendationTest(unittest.TestCase):
    def test_every_level_and_area_builds(self):
        for level in recommendations.LEVEL_POOL:
            for area in list(recommendations.AREA_POOL) + [None]:
                areas = [area] if area else []
                rec = recommendations.build_recommendation(level, areas, False, "s")
                self.assertTrue(1 <= len(rec["yap"]) <= 3)
                self.assertTrue(1 <= len(rec["kacin"]) <= 2)
                self.assertTrue(rec["cumle"])
                self.assertEqual(rec["kaynak"], "kural")
                tip = recommendations.student_tip(level, areas, "s")
                self.assertTrue(tip)

    def test_safety_overrides(self):
        rec = recommendations.build_recommendation("orta", ["exam"], True, "s")
        self.assertEqual(rec["kaynak"], "guvenlik")
        self.assertIn("183", rec["not"])

    def test_deterministic(self):
        a = recommendations.build_recommendation("orta", [], False, "1:2026-01-01")
        b = recommendations.build_recommendation("orta", [], False, "1:2026-01-01")
        self.assertEqual(a, b)

    def test_safety_copy_not_mutated(self):
        rec = recommendations.build_recommendation("orta", [], True, "s")
        rec["yap"].append("x")
        again = recommendations.build_recommendation("orta", [], True, "s")
        self.assertNotIn("x", again["yap"])


if __name__ == "__main__":
    unittest.main()
