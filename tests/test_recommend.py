"""Tests for the panel-technology recommendation matrix."""

import unittest

from core.recommend import (
    PANEL_OPTIONS,
    WEIGHTS,
    RecommendationInput,
    get_option,
    score_panels,
)


def _inputs(**overrides) -> RecommendationInput:
    values = dict(
        required_kwp=3.0,
        roof_area_m2=50.0,
        roof_albedo=0.3,
        shading_level="none",
        target_offset=0.85,
    )
    values.update(overrides)
    return RecommendationInput(**values)


class TestRecommendation(unittest.TestCase):
    def test_weights_sum_to_one(self):
        self.assertAlmostEqual(sum(WEIGHTS.values()), 1.0)

    def test_all_options_ranked_best_first(self):
        scores = score_panels(_inputs())
        self.assertEqual(len(scores), len(PANEL_OPTIONS))
        values = [score.match_pct for score in scores]
        self.assertEqual(values, sorted(values, reverse=True))
        for score in scores:
            self.assertGreaterEqual(score.match_pct, 0)
            self.assertLessEqual(score.match_pct, 100)
            self.assertIn(score.weakest_factor, WEIGHTS)

    def test_hjt_has_best_temperature_score(self):
        scores = {s.option.key: s for s in score_panels(_inputs())}
        best = max(scores, key=lambda key: scores[key].factor_scores["temperature"])
        self.assertEqual(best, "hjt")

    def test_poly_has_best_budget_score(self):
        scores = {s.option.key: s for s in score_panels(_inputs())}
        self.assertAlmostEqual(scores["poly"].factor_scores["budget"], 1.0)

    def test_shading_penalises_bifacial(self):
        clear = {s.option.key: s for s in score_panels(_inputs(shading_level="none"))}
        shaded = {s.option.key: s for s in score_panels(_inputs(shading_level="high"))}
        self.assertGreater(
            clear["bifacial"].factor_scores["shading"],
            shaded["bifacial"].factor_scores["shading"],
        )
        self.assertGreater(clear["bifacial"].match_pct, shaded["bifacial"].match_pct)

    def test_white_roof_helps_bifacial(self):
        dark = {s.option.key: s for s in score_panels(_inputs(roof_albedo=0.2))}
        white = {s.option.key: s for s in score_panels(_inputs(roof_albedo=0.8))}
        self.assertGreater(
            white["bifacial"].factor_scores["albedo_mounting"],
            dark["bifacial"].factor_scores["albedo_mounting"],
        )

    def test_small_roof_favours_compact_panels(self):
        scores = {
            s.option.key: s
            for s in score_panels(_inputs(roof_area_m2=20.0, required_kwp=3.0))
        }
        # HJT needs 6.4 m2/kWp (19.2 m2) and fits; poly needs 7.4 (22.2 m2) and does not.
        self.assertAlmostEqual(scores["hjt"].factor_scores["roof_fit"], 1.0)
        self.assertLess(scores["poly"].factor_scores["roof_fit"], 1.0)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            _inputs(shading_level="extreme")
        with self.assertRaises(ValueError):
            _inputs(roof_albedo=1.5)
        with self.assertRaises(ValueError):
            _inputs(required_kwp=0)
        with self.assertRaises(ValueError):
            _inputs(target_offset=0)
        with self.assertRaises(KeyError):
            get_option("perovskite")


if __name__ == "__main__":
    unittest.main()
