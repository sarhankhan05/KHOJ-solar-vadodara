"""Tests for the MGVCL tariff model (F8-F11)."""

import unittest

from core.tariff import (
    DEFAULT_TARIFF,
    bill_breakdown,
    energy_charge_inr,
    escalate_tariff,
    fixed_charge_inr,
    marginal_rate_inr,
)


class TestTariff(unittest.TestCase):
    def test_energy_slabs(self):
        self.assertAlmostEqual(energy_charge_inr(0), 0.0)
        self.assertAlmostEqual(energy_charge_inr(50), 152.5)
        self.assertAlmostEqual(energy_charge_inr(100), 327.5)
        self.assertAlmostEqual(energy_charge_inr(250), 950.0)
        self.assertAlmostEqual(energy_charge_inr(300), 1210.0)

    def test_fixed_charge_bands(self):
        self.assertEqual(fixed_charge_inr(1.5), 15.0)
        self.assertEqual(fixed_charge_inr(2.0), 15.0)
        self.assertEqual(fixed_charge_inr(3.0), 25.0)
        self.assertEqual(fixed_charge_inr(5.0), 45.0)
        self.assertEqual(fixed_charge_inr(7.0), 70.0)

    def test_bill_breakdown_components(self):
        bill = bill_breakdown(300, 3.0)
        self.assertAlmostEqual(bill.energy_inr, 1210.0)
        self.assertAlmostEqual(bill.fpppa_inr, 783.279)
        self.assertAlmostEqual(bill.duty_inr, 298.99185)
        self.assertEqual(bill.fixed_inr, 25.0)
        self.assertAlmostEqual(bill.total_inr, 2317.27085)

    def test_marginal_rate_by_slab(self):
        # 40 units -> first slab; 50 -> next unit is in the second slab; 300 -> top slab.
        self.assertAlmostEqual(
            marginal_rate_inr(40), (3.05 * 1.0399 + 2.45) * 1.15, places=9
        )
        self.assertAlmostEqual(
            marginal_rate_inr(50), (3.50 * 1.0399 + 2.45) * 1.15, places=9
        )
        self.assertAlmostEqual(
            marginal_rate_inr(300), (5.20 * 1.0399 + 2.45) * 1.15, places=9
        )

    def test_escalation_scales_rates(self):
        escalated = escalate_tariff(DEFAULT_TARIFF, 1.1)
        self.assertAlmostEqual(energy_charge_inr(100, escalated), 327.5 * 1.1)
        self.assertAlmostEqual(fixed_charge_inr(3, escalated), 27.5)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            energy_charge_inr(-1)
        with self.assertRaises(ValueError):
            fixed_charge_inr(0)


if __name__ == "__main__":
    unittest.main()
