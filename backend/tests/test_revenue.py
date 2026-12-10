"""Positive-offset ("sell extra units to MGVCL") mode and the 'Others' surface."""

import unittest

from fastapi.testclient import TestClient

from api.main import app
from core.design import optimise_offset
from core.sizing import MAX_SURPLUS_OFFSET, SizingInput, size_system

client = TestClient(app)


class SizingSurplusTests(unittest.TestCase):
    def test_default_still_capped_at_100(self):
        with self.assertRaises(ValueError):
            SizingInput(annual_consumption_kwh=4000, target_offset=1.2)

    def test_surplus_mode_sizes_above_demand(self):
        base = size_system(SizingInput(annual_consumption_kwh=4000, target_offset=1.0))
        more = size_system(
            SizingInput(annual_consumption_kwh=4000, target_offset=1.25, allow_surplus=True)
        )
        self.assertAlmostEqual(more.final_kwp, base.final_kwp * 1.25, places=6)

    def test_surplus_mode_has_a_ceiling(self):
        with self.assertRaises(ValueError):
            SizingInput(
                annual_consumption_kwh=4000,
                target_offset=MAX_SURPLUS_OFFSET + 0.05,
                allow_surplus=True,
            )

    def test_roof_still_limits_surplus_mode(self):
        r = size_system(
            SizingInput(
                annual_consumption_kwh=6000,
                target_offset=1.5,
                allow_surplus=True,
                usable_roof_area_m2=14.0,
            )
        )
        self.assertEqual(r.limiting_factor, "roof")
        self.assertIn("roof_limited", r.flags)


class SweepTests(unittest.TestCase):
    def test_default_sweep_unchanged(self):
        from api import service

        inp = service.CalcInput()
        data = service.payload(service.compute(inp))
        offs = [s["offset"] for s in data["offset"]["scenarios"]]
        self.assertAlmostEqual(offs[0], 0.5)
        self.assertAlmostEqual(offs[-1], 1.0)
        self.assertFalse(data["revenue"]["enabled"])

    def test_sweep_rejects_above_100_without_flag(self):
        with self.assertRaises(ValueError):
            optimise_offset(None, max_offset=1.3)  # validated before use


class ApiTests(unittest.TestCase):
    def test_above_100_needs_opt_in(self):
        r = client.post("/api/calculate", json={"offset_pct": 120})
        self.assertEqual(r.status_code, 422)

    def test_revenue_mode_changes_everything_consistently(self):
        base = client.post("/api/calculate", json={"offset_pct": 100, "roof_m2": 300}).json()
        rev = client.post(
            "/api/calculate",
            json={"offset_pct": 130, "sell_surplus": True, "roof_m2": 300},
        ).json()
        self.assertTrue(rev["revenue"]["enabled"])
        self.assertGreater(rev["summary"]["recommended_kwp"], base["summary"]["recommended_kwp"] * 1.25)
        self.assertGreater(rev["revenue"]["export_kwh_year1"], base["revenue"]["export_kwh_year1"])
        self.assertGreater(rev["revenue"]["export_income_year1_inr"], base["revenue"]["export_income_year1_inr"])
        self.assertAlmostEqual(rev["offset"]["scenarios"][-1]["offset"], 1.5)
        titles = [a["title"] for a in rev["advice"]]
        self.assertIn("Confirm surplus-sale terms with MGVCL first", titles)
        self.assertNotIn("You may be oversizing", titles)
        self.assertNotIn("80-90% offset usually gives the best return", titles)

    def test_normal_mode_numbers_unchanged_by_flag_off(self):
        a = client.post("/api/calculate", json={"offset_pct": 85}).json()
        b = client.post("/api/calculate", json={"offset_pct": 85, "sell_surplus": False}).json()
        self.assertEqual(a["summary"], b["summary"])
        self.assertEqual(len(a["offset"]["scenarios"]), 11)

    def test_pdf_in_revenue_mode(self):
        r = client.post(
            "/api/report", json={"offset_pct": 125, "sell_surplus": True, "roof_m2": 300}
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"%PDF"))

    def test_others_surface(self):
        meta = client.get("/api/meta").json()
        labels = [t["label"] for t in meta["roof_types"]]
        self.assertEqual(len(labels), 6)
        self.assertEqual(labels[-1], "Others")
        r = client.post("/api/calculate", json={"roof_type": "Others"})
        self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()
