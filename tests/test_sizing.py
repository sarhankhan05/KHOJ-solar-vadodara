"""Tests for the sizing engine (formulas F1-F3 in docs/FORMULAS.md)."""

import unittest

from core.irradiance import annual_average_psh, monthly_energy_share
from core.sizing import SizingInput, size_system, specific_yield_kwh_per_kwp


class TestIrradiance(unittest.TestCase):
    def test_annual_psh_matches_nasa_power(self):
        # Day-weighted mean of the monthly NASA POWER climatology.
        self.assertAlmostEqual(annual_average_psh(), 5.41, places=2)

    def test_monthly_shares_sum_to_one(self):
        shares = monthly_energy_share()
        self.assertAlmostEqual(sum(shares.values()), 1.0, places=12)
        # May is the peak month, August the monsoon trough.
        self.assertGreater(shares["May"], shares["Aug"])


class TestSizing(unittest.TestCase):
    def test_specific_yield_defaults(self):
        # F1: 5.41 PSH x 365 x 0.76 PR ~= 1500 kWh/kWp/yr.
        self.assertAlmostEqual(specific_yield_kwh_per_kwp(5.41, 0.76), 1500.734, places=3)

    def test_golden_record_matches_installed_system(self):
        # Field record: 379.25 kWh/month, 3.3 kWp installed.
        # F2 at 100% offset, PSH 5.41, PR 0.75 -> 3.07 kWp (the survey site has 3.3).
        result = size_system(
            SizingInput(
                annual_consumption_kwh=379.25 * 12,
                target_offset=1.0,
                psh=5.41,
                pr=0.75,
            )
        )
        self.assertAlmostEqual(result.demand_kwp, 3.07, places=2)
        self.assertEqual(result.limiting_factor, "demand")
        self.assertIsNone(result.roof_kwp)

    def test_roof_constrains_size(self):
        result = size_system(
            SizingInput(
                annual_consumption_kwh=4551,
                target_offset=1.0,
                psh=5.41,
                pr=0.75,
                usable_roof_area_m2=15.0,
                area_per_kwp_m2=7.0,
            )
        )
        self.assertEqual(result.limiting_factor, "roof")
        self.assertAlmostEqual(result.final_kwp, 15.0 / 7.0, places=9)
        self.assertIn("roof_limited", result.flags)

    def test_sanctioned_load_is_a_flag_not_a_cap(self):
        result = size_system(
            SizingInput(
                annual_consumption_kwh=6000,
                target_offset=1.0,
                sanctioned_load_kw=2.0,
            )
        )
        self.assertIn("above_sanctioned_load", result.flags)
        self.assertGreater(result.final_kwp, 2.0)

    def test_subsidy_cap_flag(self):
        result = size_system(SizingInput(annual_consumption_kwh=6000))
        self.assertIn("above_subsidy_cap", result.flags)
        self.assertGreater(result.final_kwp, 3.0)

    def test_expected_generation(self):
        result = size_system(SizingInput(annual_consumption_kwh=4551))
        self.assertAlmostEqual(
            result.expected_annual_generation_kwh,
            result.final_kwp * result.specific_yield_kwh_per_kwp,
            places=9,
        )

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            SizingInput(annual_consumption_kwh=0)
        with self.assertRaises(ValueError):
            SizingInput(annual_consumption_kwh=1000, target_offset=1.5)
        with self.assertRaises(ValueError):
            SizingInput(annual_consumption_kwh=1000, pr=0)
        with self.assertRaises(ValueError):
            SizingInput(annual_consumption_kwh=1000, usable_roof_area_m2=-5)


if __name__ == "__main__":
    unittest.main()
