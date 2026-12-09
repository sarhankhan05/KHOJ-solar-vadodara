"""Tests for the load-shifting engine (F19-F24)."""

import unittest

from core.load_shift import (
    APPLIANCES,
    ApplianceShift,
    LoadShiftInput,
    annual_export_kwh,
    estimate_load_shift,
    get_appliance,
    shiftable_kwh_per_day,
)


def _ev_shift(share: float = 0.1) -> tuple[ApplianceShift, ...]:
    # EV: 7.5 kWh/use x 0.3 uses/day x share -> 0.225 kWh/day at share 0.1.
    return (ApplianceShift("ev_charging", uses_per_day=0.3, shift_share=share),)


class TestApplianceLibrary(unittest.TestCase):
    def test_keys_unique(self):
        keys = [appliance.key for appliance in APPLIANCES]
        self.assertEqual(len(keys), len(set(keys)))

    def test_unknown_appliance(self):
        with self.assertRaises(KeyError):
            get_appliance("toaster")

    def test_shiftable_energy_per_day(self):
        self.assertAlmostEqual(shiftable_kwh_per_day(_ev_shift(0.1)), 0.225)
        self.assertAlmostEqual(
            shiftable_kwh_per_day(
                (ApplianceShift("washing_machine", 2.0, 0.5),)
            ),
            0.5,  # 0.5 kWh x 2 uses x 0.5 share
        )


class TestExportEstimate(unittest.TestCase):
    def test_no_generation_no_export(self):
        self.assertEqual(annual_export_kwh(0, 4000), 0)

    def test_seasonality_creates_export_even_without_annual_surplus(self):
        # Same annual totals, but May generation exceeds even consumption.
        self.assertGreater(annual_export_kwh(4000, 4000), 0)


class TestLoadShiftValue(unittest.TestCase):
    def _value(self, generation: float, tou: float = 0.0, share: float = 0.1):
        return estimate_load_shift(
            LoadShiftInput(
                shifts=_ev_shift(share),
                annual_generation_kwh=generation,
                annual_consumption_kwh=4000,
                marginal_rate_inr=8.0,
                export_rate_inr=2.25,
                baseline_annual_bill_inr=10000,
                tou_concession_inr_per_kwh=tou,
            )
        )

    def test_no_surplus_and_no_tou_has_no_value(self):
        result = self._value(generation=0)
        self.assertEqual(result.annual_value_inr, 0)
        self.assertIn("No monthly export surplus", result.notes[0])

    def test_tou_only_value_without_surplus(self):
        result = self._value(generation=0, tou=0.6)
        self.assertAlmostEqual(result.annual_shifted_kwh, 0.225 * 365)
        self.assertAlmostEqual(result.tou_value_inr, 0.225 * 365 * 0.6)
        self.assertAlmostEqual(result.annual_value_inr, result.tou_value_inr)

    def test_export_arbitrage_value(self):
        result = self._value(generation=20_000)
        self.assertAlmostEqual(result.avoided_export_kwh, 0.225 * 365)
        self.assertAlmostEqual(
            result.arbitrage_value_inr, 0.225 * 365 * (8.0 - 2.25)
        )
        self.assertEqual(result.tou_value_inr, 0)

    def test_bill_reduction_percentage(self):
        result = self._value(generation=0, tou=0.6)
        self.assertAlmostEqual(
            result.bill_reduction_pct, result.annual_value_inr / 10000 * 100
        )

    def test_no_baseline_gives_none_percentage(self):
        result = estimate_load_shift(
            LoadShiftInput(
                shifts=_ev_shift(),
                annual_generation_kwh=0,
                annual_consumption_kwh=4000,
                marginal_rate_inr=8.0,
            )
        )
        self.assertIsNone(result.bill_reduction_pct)

    def test_shift_beyond_export_gets_tou_on_remainder(self):
        result = self._value(generation=0, tou=0.6)
        self.assertEqual(result.avoided_export_kwh, 0)
        self.assertAlmostEqual(result.tou_value_inr, result.annual_shifted_kwh * 0.6)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            ApplianceShift("ev_charging", uses_per_day=1, shift_share=1.5)
        with self.assertRaises(ValueError):
            ApplianceShift("ev_charging", uses_per_day=-1, shift_share=0.5)
        with self.assertRaises(ValueError):
            LoadShiftInput(
                shifts=(),
                annual_generation_kwh=-1,
                annual_consumption_kwh=0,
                marginal_rate_inr=1,
            )
        with self.assertRaises(ValueError):
            LoadShiftInput(
                shifts=(),
                annual_generation_kwh=0,
                annual_consumption_kwh=0,
                marginal_rate_inr=1,
                days_per_year=0,
            )


if __name__ == "__main__":
    unittest.main()
