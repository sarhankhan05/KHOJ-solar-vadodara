"""Load-shifting guide: day model, appliance catalogue, planner, advice, API, workbook."""

import io
import json
import math
import unittest

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from api.main import app
from core import day_model
from core.appliance_catalog import CATALOG, availability, get_flex
from core.shift_guide import build_guide
from core.shift_planner import ApplianceChoice, PlanInput, catalog_json, clock, run_plan, willingness_sweep

client = TestClient(app)

GEN = 3.3 * 5.41 * 0.67 * 365  # a 3.3 kWp system, about 4,000 units a year
LOSSLESS = ("washing_machine", "dishwasher", "water_pump", "ev_charging", "ev_two_wheeler")


def plan(keys=("washing_machine", "dishwasher"), **kw):
    base = dict(monthly_kwh=379.0, annual_generation_kwh=GEN, willingness=0.5, presence="mostly", automation=True)
    base.update(kw)
    return PlanInput(choices=tuple(ApplianceChoice(k) for k in keys), **base)


class DayModelTests(unittest.TestCase):
    def test_sun_shape_sums_to_one_and_is_dark_at_night(self):
        for m in range(12):
            shape = day_model.sun_shape(m)
            self.assertEqual(len(shape), 48)
            self.assertAlmostEqual(sum(shape), 1.0)
            self.assertEqual(shape[0], 0.0)  # midnight
            self.assertEqual(shape[47], 0.0)
            self.assertEqual(max(range(48), key=lambda k: shape[k]) // 2 in (12, 13), True)

    def test_days_are_longer_in_summer(self):
        rise_j, set_j = day_model.daylight_hours(0)
        rise_u, set_u = day_model.daylight_hours(5)
        self.assertGreater(set_u - rise_u, set_j - rise_j + 2.0)
        for m in range(12):
            noon = day_model.solar_noon_hour(m)
            self.assertTrue(12.2 < noon < 13.0)

    def test_clear_and_cloudy_day_keep_the_monthly_energy(self):
        for m in range(12):
            kinds = day_model.day_types(m, 10.0)
            self.assertAlmostEqual(sum(w * sum(e) for _, w, e in kinds), 10.0)
            clear, cloudy = kinds
            self.assertGreater(sum(clear[2]), sum(cloudy[2]))
        self.assertEqual(sum(sum(e) for *_, e in day_model.day_types(3, 0.0)), 0.0)

    def test_monsoon_has_fewer_clear_days(self):
        self.assertLess(day_model.CLEAR_DAY_SHARE[6], day_model.CLEAR_DAY_SHARE[1])

    def test_home_shape_sums_to_one_and_follows_presence(self):
        for presence in day_model.PRESENCE_LEVELS:
            for m in range(12):
                self.assertAlmostEqual(sum(day_model.home_shape(m, presence)), 1.0)
        noon = slice(2 * 10, 2 * 16)
        home = sum(day_model.home_shape(1, "mostly")[noon])
        away = sum(day_model.home_shape(1, "rarely")[noon])
        self.assertGreater(home, away * 1.4)

    def test_custom_shape_is_used_and_checked(self):
        shape = day_model.home_shape(0, custom=tuple([1.0] * 24))
        self.assertAlmostEqual(shape[10], 1 / 48)
        with self.assertRaises(ValueError):
            day_model.home_shape(0, custom=(1.0,) * 23)
        with self.assertRaises(ValueError):
            day_model.home_shape(0, custom=(0.0,) * 24)
        with self.assertRaises(ValueError):
            day_model.home_shape(0, presence="never")


class CatalogueTests(unittest.TestCase):
    def test_every_appliance_is_well_formed(self):
        for a in CATALOG:
            self.assertEqual(len(a.season), 12)
            self.assertTrue(any(v.key == a.default_variant for v in a.variants))
            self.assertAlmostEqual(sum(w for _, w in a.habitual_starts), 1.0)
            self.assertLess(a.window[0], a.window[1])
            for v in a.variants:
                self.assertGreater(v.kwh_per_use, 0)
                self.assertGreater(v.run_hours, 0)
                self.assertLessEqual(v.run_hours * (1 + a.loss_factor) * a.max_stretch, a.window[1] - a.window[0] + 1e-9)

    def test_unknown_names_are_rejected(self):
        with self.assertRaises(KeyError):
            get_flex("toaster")
        with self.assertRaises(KeyError):
            get_flex("washing_machine").variant("huge")

    def test_availability_rules(self):
        washer, ev, pump, ac = (get_flex(k) for k in ("washing_machine", "ev_charging", "water_pump", "ac_precool"))
        # being home more often never makes a move less practical
        for app in (washer, ev, pump, ac):
            for auto in (False, True):
                self.assertGreaterEqual(availability(app, "mostly", auto), availability(app, "sometimes", auto))
                self.assertGreaterEqual(availability(app, "sometimes", auto), availability(app, "rarely", auto))
        # a timer unlocks a washer for someone who is out, but cannot bring a car home
        self.assertGreater(availability(washer, "rarely", True), availability(washer, "rarely", False) * 3)
        self.assertEqual(availability(ev, "rarely", True), availability(ev, "rarely", False))
        self.assertGreater(availability(pump, "rarely", True), 0.9)
        with self.assertRaises(ValueError):
            availability(washer, "sometimes-ish", False)


class PlannerTests(unittest.TestCase):
    def test_nothing_selected_changes_nothing(self):
        r = run_plan(plan(()))
        s = r["summary"]
        self.assertEqual(s["moved_kwh_year"], 0)
        self.assertEqual(s["value_net_billing_inr"], 0)
        self.assertEqual(s["value_net_metering_inr"], 0)
        self.assertAlmostEqual(s["self_consumption_before_pct"], s["self_consumption_after_pct"])
        self.assertEqual(r["appliances"], [])

    def test_zero_willingness_moves_nothing(self):
        r = run_plan(plan(willingness=0.0))
        self.assertEqual(r["summary"]["moved_kwh_year"], 0)
        for a in r["appliances"]:
            self.assertEqual(a["value_net_billing_inr"], 0)

    def test_energy_is_conserved_apart_from_the_stated_losses(self):
        keys = ("washing_machine", "water_heater", "ac_precool", "dishwasher")
        r = run_plan(plan(keys))
        total_before = sum(m["demand_kwh_day"] * m["days"] for m in r["months"])
        total_after = sum(sum(d["demand_after"]) * m["days"] for d, m in zip(r["typical_days"], r["months"]))
        self.assertAlmostEqual(total_after - total_before, r["summary"]["extra_kwh_year"], places=3)
        # and the household still uses what its bill says
        self.assertAlmostEqual(total_before, 379.0 * 12, delta=0.5)

    def test_lossless_moves_do_not_change_the_net_metering_bill(self):
        """The central rule: billing-cycle net metering ignores the hour, so timing is worth nothing."""
        r = run_plan(plan(LOSSLESS, smart_meter=False, willingness=1.0))
        self.assertGreater(r["summary"]["moved_kwh_year"], 100)
        self.assertAlmostEqual(r["summary"]["value_net_metering_inr"], 0.0, places=6)
        for a in r["appliances"]:
            self.assertAlmostEqual(a["value_net_metering_inr"], 0.0, places=6)

    def test_wasteful_moves_cost_money_under_net_metering(self):
        r = run_plan(plan(("water_heater", "ac_precool"), willingness=1.0))
        self.assertLess(r["summary"]["value_net_metering_inr"], 0)
        self.assertGreater(r["summary"]["extra_kwh_year"], 0)

    def test_net_billing_rewards_moving_into_the_sun(self):
        r = run_plan(plan(LOSSLESS, willingness=1.0))
        s = r["summary"]
        self.assertGreater(s["value_net_billing_inr"], 500)
        self.assertGreater(s["self_consumption_after_pct"], s["self_consumption_before_pct"] + 5)
        self.assertLess(s["import_after_kwh_year"], s["import_before_kwh_year"])
        self.assertLess(s["export_after_kwh_year"], s["export_before_kwh_year"])
        self.assertAlmostEqual(sum(a["value_net_billing_inr"] for a in r["appliances"]), s["value_net_billing_inr"], places=6)

    def test_more_willingness_never_lowers_self_use(self):
        sweep = willingness_sweep(plan(("washing_machine", "dishwasher", "water_pump")))
        values = [x["self_consumption_pct"] for x in sweep]
        self.assertEqual([x["share_pct"] for x in sweep], [0, 25, 50, 75, 100])
        self.assertEqual(values, sorted(values))
        self.assertEqual(sweep[0]["value_net_billing_inr"], 0)

    def test_smart_meter_changes_only_the_tou_part(self):
        keys = ("water_heater", "water_pump", "washing_machine")
        without = run_plan(plan(keys, smart_meter=False))
        with_meter = run_plan(plan(keys, smart_meter=True))
        change = with_meter["summary"]["tou_window_import_change_kwh_year"]
        gap = with_meter["summary"]["value_net_metering_inr"] - without["summary"]["value_net_metering_inr"]
        self.assertAlmostEqual(gap, 0.60 * change, places=6)
        self.assertAlmostEqual(with_meter["summary"]["value_net_billing_inr"], without["summary"]["value_net_billing_inr"])

    def test_runs_stay_inside_each_appliances_window(self):
        r = run_plan(plan(tuple(a.key for a in CATALOG), willingness=1.0))
        for a in r["appliances"]:
            lo, hi = a["window"]
            self.assertGreaterEqual(a["start_hour"], lo - 1e-9, a["key"])
            self.assertLessEqual(a["end_hour"], hi + 1e-9, a["key"])
            self.assertTrue(math.isclose(a["duration_hours"], a["run_hours"] * (1 + a["loss_factor"]) * a["stretch"]))

    def test_only_a_charger_can_be_stretched(self):
        r = run_plan(plan(tuple(a.key for a in CATALOG), willingness=1.0))
        for a in r["appliances"]:
            if a["key"] != "ev_charging":
                self.assertEqual(a["stretch"], 1.0, a["key"])
        ev = next(a for a in r["appliances"] if a["key"] == "ev_charging")
        self.assertGreaterEqual(ev["stretch"], 1.0)
        self.assertLessEqual(ev["run_power_kw"], get_flex("ev_charging").variant(None).power_kw + 1e-9)

    def test_staying_out_all_day_without_a_timer_limits_the_plan(self):
        keys = ("washing_machine", "dishwasher")
        busy = run_plan(plan(keys, presence="rarely", automation=False))
        timer = run_plan(plan(keys, presence="rarely", automation=True))
        home = run_plan(plan(keys, presence="mostly", automation=False))
        self.assertLess(busy["summary"]["moved_kwh_year"], timer["summary"]["moved_kwh_year"] / 3)
        self.assertLess(busy["summary"]["moved_kwh_year"], home["summary"]["moved_kwh_year"] / 3)

    def test_bigger_system_covers_more_of_a_run(self):
        small = run_plan(plan(("water_heater",), annual_generation_kwh=GEN * 0.5, willingness=1.0))
        big = run_plan(plan(("water_heater",), annual_generation_kwh=GEN * 2.0, willingness=1.0))
        self.assertGreater(big["appliances"][0]["coverage_pct"], small["appliances"][0]["coverage_pct"])

    def test_no_sun_means_no_cover_and_no_crash(self):
        r = run_plan(plan(annual_generation_kwh=0.0))
        self.assertEqual(r["summary"]["solar_kwh_year"], 0)
        self.assertIsNone(r["summary"]["self_consumption_after_pct"])
        self.assertAlmostEqual(r["summary"]["value_net_billing_inr"], 0.0, places=6)

    def test_a_long_appliance_list_on_a_small_bill_is_scaled_not_negative(self):
        r = run_plan(plan(tuple(a.key for a in CATALOG), monthly_kwh=60.0, willingness=1.0))
        self.assertTrue(r["summary"]["flex_scaled"])
        for day in r["typical_days"]:
            self.assertTrue(all(v >= -1e-9 for v in day["demand_before"]))
            self.assertTrue(all(v >= -1e-9 for v in day["demand_after"]))
        total = sum(m["demand_kwh_day"] * m["days"] for m in r["months"])
        self.assertAlmostEqual(total, 60.0 * 12, delta=0.5)

    def test_seasonal_use_follows_the_month(self):
        r = run_plan(plan(("water_heater",), willingness=1.0))
        by_month = r["appliances"][0]["moved_kwh_day_by_month"]
        self.assertGreater(by_month[0], by_month[5] * 3)  # a geyser works harder in January than June
        ac = run_plan(plan(("ac_precool",), willingness=1.0))["appliances"][0]["moved_kwh_day_by_month"]
        self.assertEqual(ac[0], 0.0)
        self.assertGreater(ac[4], 0.5)

    def test_monsoon_cover_is_weaker_than_the_dry_season(self):
        a = run_plan(plan(("washing_machine",), willingness=1.0))["appliances"][0]["coverage_pct_by_month"]
        self.assertLess(a[7], a[2] - 10)

    def test_output_has_the_shape_the_screens_need(self):
        r = run_plan(plan(("washing_machine", "water_heater")))
        self.assertEqual(len(r["months"]), 12)
        self.assertEqual(len(r["typical_days"]), 12)
        self.assertEqual(len(r["spare_solar"]), 12)
        for day in r["typical_days"]:
            for field in ("solar", "demand_before", "demand_after", "import_before", "import_after", "export_before", "export_after"):
                self.assertEqual(len(day[field]), 24)
        for m, day in zip(r["months"], r["typical_days"]):
            self.assertAlmostEqual(sum(day["solar"]), m["solar_kwh_day"])
        # a month's solar energy is the forecast the sizing engine made
        self.assertAlmostEqual(sum(m["generation_kwh_month"] for m in r["months"]), GEN)
        json.dumps(r)

    def test_is_deterministic(self):
        keys = ("washing_machine", "water_heater", "ev_charging")
        self.assertEqual(run_plan(plan(keys)), run_plan(plan(keys)))

    def test_bad_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            plan(monthly_kwh=0)
        with self.assertRaises(ValueError):
            plan(willingness=1.5)
        with self.assertRaises(ValueError):
            PlanInput(379.0, GEN, (ApplianceChoice("washing_machine"), ApplianceChoice("washing_machine")))
        with self.assertRaises(ValueError):
            ApplianceChoice("washing_machine", uses_per_week=100)
        with self.assertRaises(KeyError):
            ApplianceChoice("toaster")
        with self.assertRaises(KeyError):
            ApplianceChoice("washing_machine", size="huge")

    def test_sizes_and_uses_change_the_energy(self):
        small = run_plan(PlanInput(379.0, GEN, (ApplianceChoice("washing_machine", "small", 3),), 1.0, "mostly", True))
        large = run_plan(PlanInput(379.0, GEN, (ApplianceChoice("washing_machine", "large", 10),), 1.0, "mostly", True))
        self.assertGreater(large["summary"]["moved_kwh_year"], small["summary"]["moved_kwh_year"] * 5)

    def test_clock_helper(self):
        self.assertEqual(clock(0), "12:00 AM")
        self.assertEqual(clock(11.5), "11:30 AM")
        self.assertEqual(clock(13.25), "1:15 PM")
        self.assertEqual(clock(24), "12:00 AM")


class GuideTests(unittest.TestCase):
    def codes(self, g):
        return [r["code"] for r in g["recommendations"]]

    def test_nothing_picked_gives_one_clear_instruction(self):
        g = build_guide(plan(()))
        self.assertEqual(self.codes(g), ["none_selected"])

    def test_the_billing_rule_is_always_explained(self):
        g = build_guide(plan(("washing_machine",)))
        self.assertIn("policy", self.codes(g))
        policy = next(r for r in g["recommendations"] if r["code"] == "policy")
        self.assertIn("net metering", policy["text"])
        self.assertIn("net billing", policy["text"])

    def test_priorities_are_sorted_and_valid(self):
        g = build_guide(plan(("washing_machine", "water_heater", "dishwasher", "ev_charging"), automation=False, presence="sometimes"))
        priorities = [r["priority"] for r in g["recommendations"]]
        self.assertEqual(priorities, sorted(priorities))
        self.assertTrue(set(priorities) <= {1, 2, 3})
        for r in g["recommendations"]:
            self.assertTrue(r["text"])
            self.assertIn("params", r)

    def test_a_wasteful_appliance_is_not_recommended_under_net_metering(self):
        g = build_guide(plan(("water_heater",), willingness=1.0))
        rec = next(r for r in g["recommendations"] if r["appliance"] == "water_heater")
        self.assertEqual(rec["code"], "run_if_billing_changes")
        self.assertIn("Keep your usual time", rec["text"])

    def test_an_easy_lossless_move_is_a_first_priority(self):
        g = build_guide(plan(("dishwasher",), willingness=1.0))
        rec = next(r for r in g["recommendations"] if r["appliance"] == "dishwasher")
        self.assertEqual(rec["code"], "run_at")
        self.assertEqual(rec["priority"], 1)

    def test_timer_tip_appears_only_when_it_would_help(self):
        out = ("washing_machine", "dishwasher")
        self.assertIn("unlock_timer", self.codes(build_guide(plan(out, presence="rarely", automation=False))))
        self.assertNotIn("unlock_timer", self.codes(build_guide(plan(out, presence="rarely", automation=True))))
        self.assertNotIn("unlock_timer", self.codes(build_guide(plan(out, presence="mostly", automation=False))))

    def test_smart_meter_tip_only_when_it_is_worth_something(self):
        g = build_guide(plan(("water_heater", "water_pump", "washing_machine"), smart_meter=True))
        self.assertNotIn("smart_meter", self.codes(g))

    def test_suggestions_exclude_what_is_already_picked_and_wasteful_loads(self):
        g = build_guide(plan(("washing_machine",), willingness=1.0))
        keys = [s["key"] for s in g["suggestions"]]
        self.assertNotIn("washing_machine", keys)
        self.assertNotIn("water_heater", keys)
        self.assertNotIn("ac_precool", keys)

    def test_guide_is_json_ready_and_complete(self):
        g = build_guide(plan(("washing_machine", "water_heater"), smart_meter=True), sells_surplus=True)
        json.dumps(g)
        for key in ("inputs", "months", "typical_days", "spare_solar", "appliances", "summary", "recommendations",
                    "sensitivity", "assumptions", "sources", "catalog", "suggestions"):
            self.assertIn(key, g)
        self.assertEqual(len(g["sensitivity"]), 5)
        self.assertGreaterEqual(len(g["sources"]), 8)
        for src in g["sources"]:
            self.assertTrue(src["url"].startswith("https://"))
        self.assertIn("sells_surplus", self.codes(g))

    def test_catalog_json_lists_every_appliance_with_sizes(self):
        cat = catalog_json()
        self.assertEqual(len(cat), len(CATALOG))
        for item in cat:
            self.assertEqual(len(item["sizes"]), 3)
            self.assertIn(item["default_size"], [s["key"] for s in item["sizes"]])


BODY = {"monthly_kwh": 379.25, "load_kw": 7.0, "roof_m2": 105.88, "offset_pct": 85}


class ApiTests(unittest.TestCase):
    def test_catalog_endpoint(self):
        r = client.get("/api/shift/catalog")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["presence"], ["mostly", "sometimes", "rarely"])
        self.assertEqual(len(data["appliances"]), len(CATALOG))

    def test_guide_with_defaults_uses_the_plain_appliance_list(self):
        r = client.post("/api/shift/guide", json=BODY)
        self.assertEqual(r.status_code, 200, r.text)
        g = r.json()
        self.assertEqual([a["key"] for a in g["appliances"]], sorted([a["key"] for a in g["appliances"]], key=lambda k: -next(x["moved_kwh_year"] for x in g["appliances"] if x["key"] == k)))
        self.assertEqual({a["key"] for a in g["appliances"]}, {"washing_machine", "dishwasher"})
        self.assertGreater(g["system"]["kwp"], 1)
        self.assertIn("simple_estimate_inr", g)

    def test_guide_follows_the_users_choices(self):
        body = {**BODY, "shift_items": [{"key": "water_pump", "size": "large", "uses_per_week": 14}, {"key": "ev_two_wheeler"}],
                "presence": "rarely", "automation": True, "smart_meter": True, "shift_share": 1.0}
        g = client.post("/api/shift/guide", json=body).json()
        self.assertEqual({a["key"] for a in g["appliances"]}, {"water_pump", "ev_two_wheeler"})
        pump = next(a for a in g["appliances"] if a["key"] == "water_pump")
        self.assertEqual(pump["size"], "large")
        self.assertEqual(pump["uses_per_week"], 14)
        self.assertEqual(g["inputs"]["presence"], "rarely")
        self.assertTrue(g["inputs"]["automation"] and g["inputs"]["smart_meter"])
        self.assertEqual(g["inputs"]["willingness"], 1.0)

    def test_a_bigger_system_changes_the_guide(self):
        a = client.post("/api/shift/guide", json={**BODY, "offset_pct": 60}).json()
        b = client.post("/api/shift/guide", json={**BODY, "offset_pct": 100}).json()
        self.assertGreater(b["system"]["kwp"], a["system"]["kwp"])
        self.assertGreater(b["summary"]["solar_kwh_year"] + b["summary"]["moved_kwh_year"], 0)

    def test_selling_surplus_mode_works(self):
        body = {**BODY, "offset_pct": 125, "sell_surplus": True}
        r = client.post("/api/shift/guide", json=body)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["system"]["sell_surplus"])

    def test_bad_requests_get_readable_errors(self):
        r = client.post("/api/shift/guide", json={**BODY, "shift_items": [{"key": "toaster"}]})
        self.assertEqual(r.status_code, 422)
        self.assertIn("toaster", r.text)
        r = client.post("/api/shift/guide", json={**BODY, "shift_items": [{"key": "washing_machine", "size": "huge"}]})
        self.assertEqual(r.status_code, 422)
        r = client.post("/api/shift/guide", json={**BODY, "shift_items": [{"key": "washing_machine"}, {"key": "washing_machine"}]})
        self.assertEqual(r.status_code, 422)
        r = client.post("/api/shift/guide", json={**BODY, "presence": "always"})
        self.assertEqual(r.status_code, 422)
        r = client.post("/api/shift/guide", json={**BODY, "custom_shape": [1, 2, 3]})
        self.assertEqual(r.status_code, 422)

    def test_custom_hourly_shape_is_honoured(self):
        flat = client.post("/api/shift/guide", json={**BODY, "custom_shape": [1.0] * 24}).json()
        evening = client.post("/api/shift/guide", json={**BODY, "custom_shape": [0.0] * 17 + [1.0] * 6 + [0.0]}).json()
        noon = lambda g: sum(g["typical_days"][0]["demand_before"][10:15])  # noqa: E731
        self.assertGreater(noon(flat), noon(evening))

    def test_the_guide_does_not_disturb_the_main_calculation(self):
        before = client.post("/api/calculate", json=BODY).json()
        client.post("/api/shift/guide", json={**BODY, "shift_items": [{"key": "water_pump"}]})
        client.post("/api/shift/guide.xlsx", json=BODY)
        after = client.post("/api/calculate", json=BODY).json()
        self.assertEqual(before, after)

    def test_workbook_has_every_sheet_and_charts(self):
        body = {**BODY, "shift_items": [{"key": "washing_machine"}, {"key": "dishwasher"}, {"key": "water_heater"}],
                "presence": "mostly", "automation": True}
        r = client.post("/api/shift/guide.xlsx", json=body)
        self.assertEqual(r.status_code, 200)
        self.assertIn("spreadsheetml", r.headers["content-type"])
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["Start here", "Recommendations", "Appliance plan", "Typical day", "Hourly data",
                                         "Spare solar map", "Year view", "Money", "What if", "Assumptions"])
        self.assertEqual(wb["Hourly data"].max_row, 1 + 12 * 24)
        self.assertEqual(wb["Spare solar map"].max_row, 4 + 12)
        # charts survive a save/load round trip only partially in openpyxl, so check the saved sheets' xml instead
        import zipfile
        names = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
        self.assertGreaterEqual(len([n for n in names if n.startswith("xl/charts/chart")]), 9)
        # recommendations sheet carries the same sentences as the API
        g = client.post("/api/shift/guide", json=body).json()
        texts = {c.value for row in wb["Recommendations"].iter_rows(min_row=4) for c in row if c.value}
        for rec in g["recommendations"]:
            self.assertIn(rec["text"], texts)


if __name__ == "__main__":
    unittest.main()
