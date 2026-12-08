"""Tests for hardware recommendations and the offset sweep (F30-F33)."""

import unittest

from core.degradation import get_preset
from core.design import (
    OffsetScenarioInput,
    best_offset_by_npv,
    build_advice,
    module_options,
    optimise_offset,
    recommend_inverter,
    recommended_module,
)


class TestModuleOptions(unittest.TestCase):
    def test_panel_counts(self):
        options = {
            option.wattage_wp: option
            for option in module_options(
                required_kwp=2.8, area_per_kwp_m2=7.0, roof_area_m2=105.88
            )
        }
        # ceil(2800/540) = 6 panels -> 3.24 kWp; ceil(2800/580) = 5 -> 2.90 kWp.
        self.assertEqual(options[540.0].panel_count, 6)
        self.assertAlmostEqual(options[540.0].dc_kwp, 3.24)
        self.assertEqual(options[580.0].panel_count, 5)
        self.assertAlmostEqual(options[580.0].dc_kwp, 2.90)
        self.assertAlmostEqual(options[580.0].overshoot_kwp, 0.10)

    def test_roof_fit(self):
        options = {
            option.wattage_wp: option
            for option in module_options(
                required_kwp=2.0, area_per_kwp_m2=7.0, roof_area_m2=16.0
            )
        }
        # 590 Wp: 4 panels x 590 W = 2.36 kWp -> 16.52 m2 (too big)
        # 540 Wp: 4 panels x 540 W = 2.16 kWp -> 15.12 m2 (fits)
        self.assertFalse(options[590.0].fits_roof)
        self.assertTrue(options[540.0].fits_roof)

    def test_recommended_module_fewest_panels_that_fits(self):
        options = module_options(
            required_kwp=2.8, area_per_kwp_m2=7.0, roof_area_m2=105.88
        )
        recommended = recommended_module(options)
        self.assertIsNotNone(recommended)
        # 580 and 590 both need 5 panels; the smaller DC wins the tie.
        self.assertEqual(recommended.wattage_wp, 580.0)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            module_options(0, 7.0, 100.0)
        with self.assertRaises(ValueError):
            module_options(3.0, 0, 100.0)


class TestInverter(unittest.TestCase):
    def test_standard_sizes(self):
        self.assertEqual(recommend_inverter(2.8).ac_kw, 2.5)
        self.assertEqual(recommend_inverter(5.0).ac_kw, 4.0)
        self.assertEqual(recommend_inverter(1.0).ac_kw, 1.5)
        self.assertEqual(recommend_inverter(20.0).ac_kw, 10.0)

    def test_dc_ac_ratio(self):
        option = recommend_inverter(2.8)
        self.assertAlmostEqual(option.dc_ac_ratio, 2.8 / 2.5)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            recommend_inverter(0)
        with self.assertRaises(ValueError):
            recommend_inverter(3.0, dc_ac_ratio=0.8)


class TestOffsetOptimisation(unittest.TestCase):
    def _inputs(self, **overrides) -> OffsetScenarioInput:
        values = dict(
            annual_consumption_kwh=4551.0,
            psh=5.41,
            pr=0.70,
            preset=get_preset("mono_perc"),
            roof_area_m2=105.88,
            area_per_kwp_m2=7.0,
            load_kw=7.0,
            sanctioned_load_kw=7.0,
        )
        values.update(overrides)
        return OffsetScenarioInput(**values)

    def test_sweep_shape_and_monotonic_size(self):
        scenarios = optimise_offset(self._inputs())
        self.assertEqual(len(scenarios), 11)  # 0.50..1.00 step 0.05
        self.assertAlmostEqual(scenarios[0].offset, 0.50)
        self.assertAlmostEqual(scenarios[-1].offset, 1.00)
        sizes = [scenario.system_kwp for scenario in scenarios]
        self.assertEqual(sizes, sorted(sizes))

    def test_best_offset_by_npv(self):
        scenarios = optimise_offset(self._inputs())
        best = best_offset_by_npv(scenarios)
        self.assertIsNotNone(best)
        self.assertEqual(best.npv_inr, max(s.npv_inr for s in scenarios))
        # Installing nothing is not an option, but the worst offset must beat the smallest one.
        self.assertGreaterEqual(best.npv_inr, scenarios[0].npv_inr)

    def test_empty_sweep_has_no_best(self):
        self.assertIsNone(best_offset_by_npv(()))

    def test_roof_cap_flattens_the_sweep(self):
        scenarios = optimise_offset(
            self._inputs(roof_area_m2=10.0, annual_consumption_kwh=20000.0)
        )
        sizes = {round(scenario.system_kwp, 6) for scenario in scenarios}
        self.assertEqual(len(sizes), 1)

    def test_invalid_range(self):
        with self.assertRaises(ValueError):
            optimise_offset(self._inputs(), min_offset=0.9, max_offset=0.5)
        with self.assertRaises(ValueError):
            optimise_offset(self._inputs(), step=0)


class TestAdvice(unittest.TestCase):
    def test_conditional_advice(self):
        items = build_advice(
            shading_level="high",
            offset=0.95,
            payback_years=8.0,
            monthly_surplus_kwh=120.0,
            roof_limited=True,
            above_sanctioned_load=True,
            bifacial=True,
            roof_albedo=0.25,
        )
        titles = " ".join(item.title.lower() for item in items)
        for keyword in ("shade", "roof is the limit", "sanctioned-load", "oversizing",
                        "80-90%", "bifacial", "shop around"):
            self.assertIn(keyword, titles)

    def test_always_on_advice(self):
        items = build_advice()
        titles = " ".join(item.title.lower() for item in items)
        self.assertIn("clean more often", titles)
        self.assertIn("subsidy and net metering", titles)
        self.assertIn("battery", titles)

    def test_clean_case_has_no_conditional_noise(self):
        items = build_advice(shading_level="none", offset=0.85, payback_years=3.0)
        titles = " ".join(item.title.lower() for item in items)
        self.assertNotIn("shade survey", titles)
        self.assertNotIn("oversizing", titles)

    def test_priorities_are_known(self):
        for item in build_advice(shading_level="moderate"):
            self.assertIn(item.priority, {"high", "medium", "info"})


if __name__ == "__main__":
    unittest.main()
