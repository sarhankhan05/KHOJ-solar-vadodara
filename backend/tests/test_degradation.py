"""Tests for the 25-year degradation engine (formulas F4-F7)."""

import unittest

from core.degradation import (
    degradation_curve,
    first_year_energy_kwh,
    forecast_lifetime,
    get_preset,
    lifetime_energy_kwh,
    nameplate_retention,
    scenario_forecasts,
    scenario_rates,
    year_energy_kwh,
)


class TestDegradation(unittest.TestCase):
    def test_first_year_energy_matches_formula(self):
        # F4: E1 = S x PSH x 365 x PR x (1 - d1)
        e1 = first_year_energy_kwh(3.0, 5.41, 0.76, 0.015)
        expected = 3.0 * 5.41 * 365 * 0.76 * (1 - 0.015)
        self.assertAlmostEqual(e1, expected, places=9)
        self.assertAlmostEqual(e1, 4434.669, places=2)

    def test_year_energy_compounds(self):
        # F5: Ey = E1 x (1 - d)^(y-1)
        self.assertEqual(year_energy_kwh(1000.0, 0.006, 1), 1000.0)
        self.assertAlmostEqual(year_energy_kwh(1000.0, 0.006, 2), 994.0, places=9)
        self.assertAlmostEqual(
            year_energy_kwh(1000.0, 0.006, 25), 1000.0 * 0.994**24, places=9
        )

    def test_lifetime_closed_form_matches_sum(self):
        # F6 must equal the direct sum of F5.
        e1 = 4434.669
        for rate in (0.0, 0.0045, 0.006, 0.009):
            direct = sum(year_energy_kwh(e1, rate, y) for y in range(1, 26))
            self.assertAlmostEqual(
                lifetime_energy_kwh(e1, rate, 25), direct, places=6
            )

    def test_zero_degradation(self):
        self.assertAlmostEqual(lifetime_energy_kwh(1000.0, 0.0, 25), 25000.0)

    def test_curve_is_monotonic_and_complete(self):
        curve = degradation_curve(4000.0, 0.006)
        self.assertEqual(len(curve), 25)
        energies = [row.energy_kwh for row in curve]
        self.assertTrue(all(a > b for a, b in zip(energies, energies[1:])))
        self.assertAlmostEqual(curve[0].retention_vs_first_year, 1.0)

    def test_retention_at_year_25(self):
        # F7 for TOPCon: 0.99 x 0.994^24 ~= 0.857 (within the 87 % warranty).
        retention = nameplate_retention(0.01, 0.006, 25)
        self.assertAlmostEqual(retention, 0.99 * 0.994**24, places=9)
        self.assertTrue(0.80 < retention < 0.90)

    def test_scenario_ordering(self):
        preset = get_preset("topcon")
        rates = scenario_rates(preset)
        self.assertLess(rates["optimistic"], rates["base"])
        self.assertLess(rates["base"], rates["conservative"])

        forecasts = scenario_forecasts(3.0, 5.41, 0.76, preset)
        self.assertGreater(
            forecasts["optimistic"].lifetime_energy_kwh,
            forecasts["base"].lifetime_energy_kwh,
        )
        self.assertGreater(
            forecasts["base"].lifetime_energy_kwh,
            forecasts["conservative"].lifetime_energy_kwh,
        )

    def test_forecast_consistency(self):
        preset = get_preset("mono_perc")
        forecast = forecast_lifetime(3.0, 5.41, 0.76, preset)
        self.assertAlmostEqual(
            forecast.lifetime_energy_kwh,
            sum(row.energy_kwh for row in forecast.curve),
            places=6,
        )
        self.assertEqual(forecast.curve[-1].year, 25)

    def test_unknown_preset(self):
        with self.assertRaises(KeyError):
            get_preset("perovskite")


if __name__ == "__main__":
    unittest.main()
