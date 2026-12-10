"""Tests for the MGVCL bill parser and validator (no OCR needed)."""

import unittest

from billing.bill_parser import normalize_billing_month, parse_mgvcl_bill_text
from billing.schemas import confidence_band
from billing.validation import validate_bill
from billing.schemas import MGVCLBill

BILL_TEXT = """MGVCL
Consumer No: 1234567890
Meter Number: ABC1234567
Bill Month: Jan-2026
Bill Date: 05/01/2026
Due Date: 20/01/2026
Tariff Category: RGP (Urban)
Sanctioned Load: 7.00 kW
Units Consumed: 379.25
Fixed Charges: 70.00
FPPPA: 993.88
Electricity Duty: 392.40
Total Bill Amount: 3078.38
"""

#: Structure of the printed "Detail of Electricity consumption of meter" bill.
#: Values are synthetic; the layout mirrors the Phase 1 samples.
FORMAT_A_TEXT = """Madhya Gujarat Vij Company Limited
(Detail of Electricity consumption of meter)
TEST CONSUMER
VILLAGE: Vadodara (M Corp+OG) Month of Bill: Oct,26
Meter Reading From. 01-Oct-26 To. 31-OCT-26
Consumer No: 11112222333 Bill No: 1234 Category S.D Amount Seasonal Days
Meter No: MGTAEG0000001 Tariff: RGPU Ind 4821
Phase MF Meter Status Maximum Demand Lock Ind Lock Meter Charge Code H.P/K.W Ind. Code
Days
T 1 1.1 S 7.0
KWH Reactive Night Sr. No. Bill Details Rupee/Paise
Present Rdg. 0 0 1 Fixed Chg. 70.00
Past Rdg. 0 0 2 Energy Chg. 0.00
Difference 0 0 3 Time of Use Chg. 0.00
Solar Meter Import Export Refund/Chargeable 5 Reactive Chg. 0.00
Present Rdg. 1358 6274 6 Fuel Chg @ 2.45 0.00
Past Rdg. 1242 4587 8 Electricity Duty 0.00
Difference 116 1687 -1571 9 Banking Charges 0.00
Generation Meter Generation Peak (07:00 -11: Peak (18:00 - 22:00) 10 Fuse/Misc Chg. 0.00
Present Rdg. 6527 0 0 11 DPC 0.00
Past Rdg. 5955 0 0 13 Total
Difference 572 0 0 14 Provisional Bill 0.00
15 Total Rs. (13+14) 72.79
"""

#: Structure of the portal "E-ELECTRICITY BILL" (two-month period).
FORMAT_B_TEXT = """E-ELECTRICITY BILL : OCT-NOV,26
TEST CONSUMER
Bill Date 21-11-2026
LastDate of Payment 01-12-2026
Tariff Meter Code HP/KW Seasonal Days SD
RGPU F 3.00 0 2467.00
Customer No: 15307007213 Meter No. MGBSP-028870 1 Fixed Charges 50.00
Phase Meter Status 2 Energy Charges 0.00
Active IMP Reactive/Night EXP
Present Reading 0 11869 0 14275
Past Reading 00000000 11663 0 13892
Reading Difference -177 206 0 383
Total Consumption 354
Average Consumption 58
9 Bill Total 52.00
11 Net Total 52.00
"""


class TestBillParser(unittest.TestCase):
    def test_parses_full_bill(self):
        parsed = parse_mgvcl_bill_text(BILL_TEXT)
        bill = parsed.bill
        self.assertEqual(bill.consumer_number, "1234567890")
        self.assertEqual(bill.meter_number, "ABC1234567")
        self.assertEqual(bill.billing_month, "2026-01")
        self.assertEqual(str(bill.bill_date), "2026-01-05")
        self.assertEqual(str(bill.due_date), "2026-01-20")
        self.assertAlmostEqual(bill.units_consumed_kwh, 379.25)
        self.assertAlmostEqual(bill.sanctioned_load_kw, 7.0)
        self.assertAlmostEqual(bill.fixed_charges_inr, 70.0)
        self.assertAlmostEqual(bill.fpppa_inr, 993.88)
        self.assertAlmostEqual(bill.electricity_duty_inr, 392.40)
        self.assertAlmostEqual(bill.total_bill_inr, 3078.38)
        self.assertGreater(parsed.overall_confidence, 0.8)
        self.assertEqual(confidence_band(parsed.overall_confidence), "green")
        self.assertFalse([issue for issue in parsed.issues if issue.severity == "error"])

    def test_missing_required_fields(self):
        parsed = parse_mgvcl_bill_text("Consumer No: 1234567890")
        self.assertEqual(parsed.overall_confidence, 0.0)
        fields = {issue.field for issue in parsed.issues if issue.severity == "error"}
        self.assertIn("units_consumed_kwh", fields)
        self.assertIn("sanctioned_load_kw", fields)

    def test_misread_units_flagged(self):
        text = BILL_TEXT.replace("Units Consumed: 379.25", "Units Consumed: 37,925")
        parsed = parse_mgvcl_bill_text(text)
        self.assertTrue(
            any(
                issue.field == "units_consumed_kwh" and issue.severity == "error"
                for issue in parsed.issues
            )
        )

    def test_fixed_charge_mismatch_warns(self):
        text = BILL_TEXT.replace("Fixed Charges: 70.00", "Fixed Charges: 250.00")
        parsed = parse_mgvcl_bill_text(text)
        self.assertTrue(
            any(
                issue.field == "fixed_charges_inr" and issue.severity == "warning"
                for issue in parsed.issues
            )
        )

    def test_total_smaller_than_components_warns(self):
        text = BILL_TEXT.replace("Total Bill Amount: 3078.38", "Total Bill Amount: 100.00")
        parsed = parse_mgvcl_bill_text(text)
        self.assertTrue(
            any(issue.field == "total_bill_inr" for issue in parsed.issues)
        )

    def test_billing_month_formats(self):
        cases = {
            "Jan-2026": "2026-01",
            "January 2026": "2026-01",
            "01/2026": "2026-01",
            "2026-01": "2026-01",
            "Oct,26": "2026-10",
            "OCT-NOV,26": "2026-11",
        }
        for raw, expected in cases.items():
            self.assertEqual(normalize_billing_month(raw), expected)

    def test_format_a_printed_bill(self):
        parsed = parse_mgvcl_bill_text(FORMAT_A_TEXT)
        bill = parsed.bill
        self.assertEqual(bill.consumer_number, "11112222333")
        self.assertEqual(bill.billing_month, "2026-10")
        self.assertAlmostEqual(bill.sanctioned_load_kw, 7.0)
        self.assertAlmostEqual(bill.units_consumed_kwh, 0.0)  # net after solar
        self.assertAlmostEqual(bill.fixed_charges_inr, 70.0)
        self.assertAlmostEqual(bill.fpppa_inr, 0.0)
        self.assertAlmostEqual(bill.total_bill_inr, 72.79)
        self.assertEqual(bill.billing_period_months, 1)
        self.assertAlmostEqual(bill.solar_generation_kwh, 572.0)
        # The net-units warning must fire for a solar customer.
        self.assertTrue(
            any(
                issue.field == "units_consumed_kwh" and issue.severity == "warning"
                for issue in parsed.issues
            )
        )

    def test_format_b_e_bill(self):
        parsed = parse_mgvcl_bill_text(FORMAT_B_TEXT)
        bill = parsed.bill
        self.assertEqual(bill.consumer_number, "15307007213")
        self.assertEqual(bill.meter_number, "MGBSP-028870")
        self.assertEqual(bill.billing_month, "2026-11")
        self.assertEqual(str(bill.bill_date), "2026-11-21")
        self.assertEqual(str(bill.due_date), "2026-12-01")
        self.assertAlmostEqual(bill.sanctioned_load_kw, 3.0)
        self.assertAlmostEqual(bill.units_consumed_kwh, 354.0)
        self.assertAlmostEqual(bill.fixed_charges_inr, 50.0)
        self.assertAlmostEqual(bill.total_bill_inr, 52.0)
        self.assertEqual(bill.billing_period_months, 2)

    def test_units_from_kwh_difference_without_solar(self):
        text = "Some bill\nDifference 177 0\nFixed Chg. 60.00\n"
        parsed = parse_mgvcl_bill_text(text)
        self.assertAlmostEqual(parsed.bill.units_consumed_kwh, 177.0)
        self.assertIsNone(parsed.bill.solar_generation_kwh)

    def test_empty_text_rejected(self):
        with self.assertRaises(ValueError):
            parse_mgvcl_bill_text("   ")

    def test_validate_bill_directly(self):
        issues = validate_bill(MGVCLBill(units_consumed_kwh=100, sanctioned_load_kw=3))
        self.assertEqual(issues, ())

    def test_format_b_reading_difference_cross_check(self):
        text = """E-ELECTRICITY BILL : OCT-NOV,26
RGPU A 3.00 0 1794.00
Present Reading 76956 0 0 0
Past Reading 00075811 0 0 0
Reading Difference 1145 0 0 0
Total Consumption 5299
1 Fixed Charges 50.00
5 Fuel Charges @ 245.00 2805.25
6 Ed Charges @ 15.00 1259.88
9 Bill Total 9670.06
"""
        parsed = parse_mgvcl_bill_text(text)
        self.assertAlmostEqual(parsed.bill.units_consumed_kwh, 1145.0)
        self.assertAlmostEqual(parsed.bill.sanctioned_load_kw, 3.0)
        self.assertEqual(parsed.bill.billing_period_months, 2)
        self.assertFalse([i for i in parsed.issues if i.severity == "error"])

    def test_gujarati_spot_bill_fields(self):
        text = """MGVCL વીજ-વપરાશ બીલ
બીલ નો માસ: JUL,-AUG,26
RGPU B 6.5
હો.પા./કિ.વો.: 6.5
વપરાશ: 1583
"""
        parsed = parse_mgvcl_bill_text(text)
        self.assertEqual(parsed.bill.billing_month, "2026-08")
        self.assertEqual(parsed.bill.billing_period_months, 2)
        self.assertAlmostEqual(parsed.bill.sanctioned_load_kw, 6.5)
        self.assertAlmostEqual(parsed.bill.units_consumed_kwh, 1583.0)

    def test_bimonthly_inferred_from_history_or_fixed_charge(self):
        text = """RGPU A 1.00
Reading Difference 319
Total Consumption 1941
Fixed Charges 30.00
Month May Jul Sep
9 Bill Total 2344.41
"""
        parsed = parse_mgvcl_bill_text(text)
        self.assertEqual(parsed.bill.billing_period_months, 2)
        self.assertAlmostEqual(parsed.bill.units_consumed_kwh, 319.0)
        self.assertFalse(parsed.issues)


if __name__ == "__main__":
    unittest.main()
