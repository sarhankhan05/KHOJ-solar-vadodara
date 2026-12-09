"""Tests for subsidies, net metering and lifetime economics (F12-F18)."""

import unittest
from dataclasses import replace

from core.degradation import get_preset
from core.finance import (
    FinancialAssumptions,
    annual_savings_inr,
    central_subsidy_inr,
    generation_schedule,
    irr,
    net_metering_month,
    npv_inr,
    payback_years,
    run_financial_model,
)
from core.tariff import bill_breakdown


class TestSubsidy(unittest.TestCase):
    def test_pm_surya_ghar_tiers(self):
        self.assertEqual(central_subsidy_inr(0), 0)
        self.assertEqual(central_subsidy_inr(1.0), 30_000)
        self.assertEqual(central_subsidy_inr(2.0), 60_000)
        self.assertEqual(central_subsidy_inr(2.5), 69_000)
        self.assertEqual(central_subsidy_inr(3.0), 78_000)
        self.assertEqual(central_subsidy_inr(5.0), 78_000)


class TestNetMetering(unittest.TestCase):
    def test_no_generation_no_savings(self):
        row = net_metering_month("Jan", 300, 0, 3.0)
        self.assertAlmostEqual(row.savings_inr, 0.0)
        self.assertAlmostEqual(row.bill_after_inr, row.bill_before_inr)

    def test_full_offset_leaves_fixed_charge(self):
        row = net_metering_month("Jan", 300, 300, 3.0)
        bill = bill_breakdown(300, 3.0)
        self.assertAlmostEqual(row.savings_inr, bill.total_inr - bill.fixed_inr)
        self.assertEqual(row.surplus_kwh, 0.0)
        self.assertAlmostEqual(row.bill_after_inr, bill.fixed_inr)

    def test_surplus_earns_export_rate(self):
        row = net_metering_month("Jan", 100, 400, 3.0)
        self.assertAlmostEqual(row.surplus_kwh, 300.0)
        self.assertAlmostEqual(row.export_income_inr, 675.0)  # 300 x 2.25
        self.assertAlmostEqual(row.bill_after_inr, 25.0)

    def test_annual_savings_bounded_by_bill(self):
        # Even a huge array cannot save more than the annual bill plus exports.
        annual_bill = 12 * bill_breakdown(379.25, 3.0).total_inr
        savings = annual_savings_inr(10_000, 379.25 * 12, 3.0)
        self.assertGreater(savings, annual_bill - 12 * 25.0 - 1)
        self.assertLess(savings, annual_bill + 10_000 * 2.25)


class TestMetrics(unittest.TestCase):
    def test_payback_interpolation(self):
        self.assertAlmostEqual(payback_years(100, (40, 40, 40)), 2.5)

    def test_payback_never(self):
        self.assertIsNone(payback_years(1000, (10, 10)))

    def test_payback_zero_capex(self):
        self.assertEqual(payback_years(0, (1,)), 0.0)

    def test_npv(self):
        self.assertAlmostEqual(
            npv_inr(0.10, (-100, 60, 60)), -100 + 60 / 1.1 + 60 / 1.1**2
        )

    def test_irr_solves_npv(self):
        rate = irr((-100, 60, 60))
        self.assertIsNotNone(rate)
        self.assertAlmostEqual(npv_inr(rate, (-100, 60, 60)), 0, places=4)

    def test_irr_no_sign_change(self):
        self.assertIsNone(irr((10, 20, 30)))


class TestFinancialModel(unittest.TestCase):
    def _assumptions(self) -> FinancialAssumptions:
        schedule = generation_schedule(3.0, 5.41, 0.76, get_preset("mono_perc"))
        return FinancialAssumptions(
            system_kwp=3.0,
            annual_consumption_kwh=4551,
            generation_kwh_by_year=schedule,
            load_kw=3.0,
        )

    def test_typical_residential_case(self):
        result = run_financial_model(self._assumptions())
        self.assertEqual(result.subsidy_inr, 78_000)
        self.assertAlmostEqual(result.net_capex_inr, 3 * 60_000 - 78_000)
        self.assertIsNotNone(result.payback_years)
        self.assertTrue(2 < result.payback_years < 6)
        self.assertGreater(result.npv_inr, 0)
        self.assertIsNotNone(result.irr)
        self.assertGreater(result.irr, 0.07)
        self.assertGreater(result.lcoe_inr_per_kwh, 0)
        self.assertEqual(len(result.rows), 25)
        self.assertAlmostEqual(
            result.rows[-1].cumulative_inr, result.final_cumulative_inr
        )

    def test_inverter_replaced_once_at_year_12(self):
        result = run_financial_model(self._assumptions())
        self.assertEqual(result.rows[11].inverter_inr, 25_000)
        self.assertEqual(
            sum(row.inverter_inr for row in result.rows), 25_000
        )

    def test_no_generation_never_pays_back(self):
        result = run_financial_model(
            FinancialAssumptions(
                system_kwp=3.0,
                annual_consumption_kwh=4551,
                generation_kwh_by_year=(0.0,) * 25,
                load_kw=3.0,
            )
        )
        self.assertIsNone(result.payback_years)
        self.assertLess(result.npv_inr, 0)

    def test_export_rate_increases_savings(self):
        schedule = generation_schedule(6.0, 5.41, 0.76, get_preset("mono_perc"))
        base = FinancialAssumptions(
            system_kwp=6.0,
            annual_consumption_kwh=3000,
            generation_kwh_by_year=schedule,
        )
        low = run_financial_model(replace(base, export_rate_inr=1.0))
        high = run_financial_model(replace(base, export_rate_inr=4.0))
        self.assertGreater(high.total_savings_inr, low.total_savings_inr)

    def test_tariff_escalation_increases_savings(self):
        base = self._assumptions()
        flat = run_financial_model(replace(base, tariff_escalation=0.0))
        rising = run_financial_model(replace(base, tariff_escalation=0.05))
        self.assertGreater(rising.total_savings_inr, flat.total_savings_inr)

    def test_invalid_assumptions(self):
        with self.assertRaises(ValueError):
            FinancialAssumptions(
                system_kwp=0,
                annual_consumption_kwh=1,
                generation_kwh_by_year=(1.0,),
            )
        with self.assertRaises(ValueError):
            FinancialAssumptions(
                system_kwp=1,
                annual_consumption_kwh=1,
                generation_kwh_by_year=(),
            )


if __name__ == "__main__":
    unittest.main()
