"""Hour-by-hour load-shifting plan (core/load_profile.py + /api/load-profile)."""

import io
import unittest

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from api.main import app
from core.load_profile import (
    DEMAND_WEIGHTS,
    SLOTS,
    SOLAR_SHAPE,
    ProfileInput,
    build_profile,
    hour_label,
)
from core.load_shift import ApplianceShift

client = TestClient(app)


def shifts(*keys, share=1.0, uses=1.0):
    return tuple(ApplianceShift(k, uses, share) for k in keys)


class CoreTests(unittest.TestCase):
    def run_profile(self, gen=12.0, cons=12.5, keys=("washing_machine", "dishwasher"), **kw):
        return build_profile(ProfileInput(cons, gen, shifts(*keys), **kw))

    def test_shapes_are_normalised(self):
        self.assertEqual(len(DEMAND_WEIGHTS), SLOTS)
        self.assertEqual(len(SOLAR_SHAPE), SLOTS)
        self.assertAlmostEqual(sum(DEMAND_WEIGHTS), 100.0)

    def test_energy_is_conserved(self):
        r = self.run_profile(keys=("washing_machine", "dishwasher", "water_heater"))
        self.assertAlmostEqual(r.placed_kwh_per_day + r.unplaced_kwh_per_day, r.shiftable_kwh_per_day)
        self.assertAlmostEqual(sum(x.shifted_in_kwh for x in r.rows), r.placed_kwh_per_day)
        self.assertAlmostEqual(sum(x.solar_kwh for x in r.rows), 12.0)

    def test_only_window_hours_receive_energy(self):
        r = self.run_profile(window=(11, 14))
        for row in r.rows:
            if not (11 <= row.hour < 14):
                self.assertEqual(row.shifted_in_kwh, 0.0)

    def test_never_exceeds_headroom(self):
        r = self.run_profile(keys=("water_heater", "ev_charging"))
        for row in r.rows:
            self.assertLessEqual(row.shifted_in_kwh, max(row.solar_kwh - row.demand_kwh, 0) + 1e-9)

    def test_shifting_raises_self_consumption(self):
        r = self.run_profile()
        self.assertGreater(r.self_consumption_after_pct, r.self_consumption_before_pct)
        self.assertLessEqual(r.self_consumption_after_pct, 100.0 + 1e-9)

    def test_grid_import_never_increases(self):
        r = self.run_profile()
        for row in r.rows:
            self.assertLessEqual(row.import_after_kwh, row.import_before_kwh + 1e-9)

    def test_too_much_load_is_reported_not_dropped(self):
        r = self.run_profile(gen=3.0, keys=("ev_charging", "water_heater"))
        self.assertGreater(r.unplaced_kwh_per_day, 0)
        self.assertTrue(any("does not fit" in n for n in r.notes))
        ev = next(a for a in r.schedule if a.appliance_key == "ev_charging")
        self.assertGreaterEqual(ev.unplaced_kwh, 0)

    def test_no_appliances_and_no_sun(self):
        self.assertEqual(self.run_profile(keys=()).shiftable_kwh_per_day, 0.0)
        r = self.run_profile(gen=0.0)
        self.assertEqual(r.placed_kwh_per_day, 0.0)
        self.assertIsNone(r.self_consumption_before_pct)

    def test_best_window_is_readable(self):
        r = self.run_profile(keys=("washing_machine",))
        w = r.schedule[0].best_window
        self.assertIsNotNone(w)
        self.assertRegex(w, r"^\d{1,2} (AM|PM)-\d{1,2} (AM|PM)$")
        slot = r.schedule[0]
        self.assertLess(slot.window_start, slot.window_end)
        self.assertGreaterEqual(slot.window_start, 10)
        self.assertEqual(hour_label(11), "11 AM-12 PM")
        self.assertEqual(hour_label(7), "7-8 AM")

    def test_validation(self):
        with self.assertRaises(ValueError):
            ProfileInput(0, 5, ())
        with self.assertRaises(ValueError):
            ProfileInput(10, -1, ())
        with self.assertRaises(ValueError):
            ProfileInput(10, 5, (), window=(5, 14))
        with self.assertRaises(ValueError):
            ProfileInput(10, 5, (), daytime_share=1.0)


class ApiTests(unittest.TestCase):
    body = {"monthly_kwh": 374, "roof_m2": 60, "appliances": ["washing_machine", "dishwasher"]}

    def test_profile_endpoint(self):
        r = client.post("/api/load-profile", json=self.body)
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(len(d["rows"]), SLOTS)
        self.assertEqual(len(d["schedule"]), 2)
        self.assertGreater(d["daily_generation_kwh"], 0)

    def test_money_matches_existing_model(self):
        calc = client.post("/api/calculate", json=self.body).json()
        prof = client.post("/api/load-profile", json=self.body).json()
        self.assertAlmostEqual(prof["money"]["annual_value_inr"], calc["load_shift"]["annual_value_inr"])
        self.assertAlmostEqual(prof["summary"]["shiftable_kwh_per_day"], calc["load_shift"]["shiftable_kwh_per_day"])

    def test_calculate_is_unchanged_by_the_new_endpoint(self):
        before = client.post("/api/calculate", json=self.body).json()
        client.post("/api/load-profile", json=self.body)
        after = client.post("/api/calculate", json=self.body).json()
        self.assertEqual(before, after)
        self.assertNotIn("load_profile", before)

    def test_summer_has_more_sun_than_monsoon(self):
        may = client.post("/api/load-profile", json={**self.body, "month": 5}).json()
        jul = client.post("/api/load-profile", json={**self.body, "month": 7}).json()
        self.assertGreater(may["daily_generation_kwh"], jul["daily_generation_kwh"])
        self.assertEqual(may["period"], "Average day in May")

    def test_bad_month_and_appliance(self):
        self.assertEqual(client.post("/api/load-profile", json={**self.body, "month": 13}).status_code, 422)
        self.assertEqual(client.post("/api/load-profile", json={**self.body, "appliances": ["toaster"]}).status_code, 422)

    def test_revenue_mode_works_with_profile(self):
        r = client.post("/api/load-profile", json={**self.body, "offset_pct": 125, "sell_surplus": True})
        self.assertEqual(r.status_code, 200)

    def test_excel_export(self):
        r = client.post("/api/load-profile.xlsx", json=self.body)
        self.assertEqual(r.status_code, 200)
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["Summary", "Hourly", "Schedule"])
        self.assertEqual(wb["Hourly"].max_row, SLOTS + 1)


if __name__ == "__main__":
    unittest.main()
