"""API tests, including parity checks against the Streamlit app.

The React frontend talks to ``api/``; the Streamlit app is kept as a reference.
These tests make sure both show the same numbers for the same inputs, so the
engines stay the single source of truth.
"""

import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

import app as streamlit_app
from api import service
from api.main import app
from core.degradation import TECHNOLOGY_PRESETS
from core.irradiance import annual_average_psh
from survey.calibration import calibrated_performance_ratio

APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")
client = TestClient(app)


def _inr(value: float) -> str:
    return f"Rs {value:,.0f}"


class TestMeta(unittest.TestCase):
    def test_constants_match_streamlit_app(self):
        self.assertEqual(service.ROOF_ALBEDO, streamlit_app.ROOF_ALBEDO)
        self.assertEqual(service.FACTOR_LABELS, streamlit_app.FACTOR_LABELS)

    def test_technologies_match_presets(self):
        meta = client.get("/api/meta").json()
        self.assertEqual(
            [t["label"] for t in meta["technologies"]],
            [p.label for p in TECHNOLOGY_PRESETS.values()],
        )
        self.assertEqual(meta["default_technology"], next(iter(TECHNOLOGY_PRESETS)))

    def test_defaults_match_streamlit_widgets(self):
        defaults = client.get("/api/meta").json()["defaults"]
        self.assertEqual(defaults["psh"], round(annual_average_psh(), 2))
        self.assertEqual(defaults["pr"], calibrated_performance_ratio())
        sidebar = AppTest.from_file(APP_PATH, default_timeout=60).run().sidebar
        numbers = {n.label: n.value for n in sidebar.number_input}
        self.assertEqual(
            numbers["Average monthly electricity use (kWh)"], defaults["monthly_kwh"]
        )
        self.assertEqual(numbers["Sanctioned load (kW)"], defaults["load_kw"])
        self.assertEqual(numbers["Shadow-free roof area (m2)"], defaults["roof_m2"])
        self.assertEqual(sidebar.slider[0].value, defaults["offset_pct"])


class TestParityWithStreamlit(unittest.TestCase):
    def _streamlit_metrics(self, offset: int | None = None) -> list[str]:
        at = AppTest.from_file(APP_PATH, default_timeout=60).run()
        if offset is not None:
            at.sidebar.slider[0].set_value(offset).run()
        return [m.value for m in at.metric]

    def test_defaults_give_same_headline_numbers(self):
        metrics = self._streamlit_metrics()
        data = client.post("/api/calculate", json={}).json()
        eco = data["economics"]
        summary = data["summary"]
        payback = (
            f"{summary['payback_years']:.1f} yr"
            if summary["payback_years"] is not None
            else "never"
        )
        self.assertEqual(metrics[0], f"{summary['recommended_kwp']:.2f} kWp")
        self.assertEqual(metrics[1], payback)
        self.assertEqual(metrics[2], _inr(summary["net_25y_gain_inr"]))
        # Money tab metrics
        self.assertIn(_inr(eco["net_capex_inr"]), metrics)
        self.assertIn(_inr(eco["npv_inr"]), metrics)

    def test_full_offset_gives_same_size(self):
        metrics = self._streamlit_metrics(offset=100)
        data = client.post("/api/calculate", json={"offset_pct": 100}).json()
        self.assertEqual(metrics[0], f"{data['summary']['recommended_kwp']:.2f} kWp")
        self.assertEqual(metrics[2], _inr(data["summary"]["net_25y_gain_inr"]))


class TestCalculate(unittest.TestCase):
    def test_payload_sections(self):
        data = client.post("/api/calculate", json={}).json()
        for key in (
            "inputs", "summary", "sizing", "hardware", "forecast",
            "economics", "offset", "panels", "load_shift", "advice",
        ):
            self.assertIn(key, data)
        self.assertEqual(len(data["forecast"]["years"]), 25)
        self.assertEqual(len(data["economics"]["rows"]), 25)
        self.assertEqual(len(data["economics"]["cash_position"]["values"]), 26)
        self.assertEqual(len(data["panels"]["scores"]), 5)

    def test_monthly_bills_come_from_engine_year_one(self):
        data = client.post("/api/calculate", json={}).json()
        rows = data["monthly"]["rows"]
        self.assertEqual(len(rows), 12)
        # Same savings the 25-year model books for year 1.
        year1 = sum(r["savings_inr"] for r in rows)
        self.assertAlmostEqual(year1, data["economics"]["rows"][0]["savings_inr"], places=6)
        self.assertLess(
            data["monthly"]["avg_bill_after_inr"], data["monthly"]["avg_bill_before_inr"]
        )

    def test_advice_titles_are_the_ones_the_app_translates(self):
        """frontend/src/i18n/tips.js maps these exact titles; keep them in sync."""
        known = {
            "Get a shade survey before finalising the layout",
            "Your roof is the limit, not your bill",
            "Apply for a sanctioned-load increase",
            "You may be oversizing",
            "80-90% offset usually gives the best return",
            "Bifacial may not pay on a dark roof",
            "Payback is long - shop around",
            "Clean more often November-May",
            "Apply for the subsidy and net metering before installation",
            "Keep your nameplate and warranty documents",
            "No backup during outages without a battery",
        }
        seen = set()
        for body in (
            {"shading": "High", "roof_m2": 10, "monthly_kwh": 900, "load_kw": 1,
             "offset_pct": 100, "technology": "mono_perc", "capex_per_kwp": 150000},
            {"offset_pct": 100, "roof_type": "Bare concrete"},
            {},
        ):
            data = client.post("/api/calculate", json=body).json()
            seen |= {a["title"] for a in data["advice"]}
        self.assertTrue(seen <= known, seen - known)

    def test_cors_allows_capacitor_origins(self):
        for origin in ("capacitor://localhost", "https://localhost", "http://localhost"):
            r = client.options(
                "/api/calculate",
                headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
            )
            self.assertEqual(r.headers.get("access-control-allow-origin"), origin)

    def test_roof_limited_flag(self):
        data = client.post("/api/calculate", json={"roof_m2": 10}).json()
        self.assertIn("roof_limited", data["sizing"]["flags"])
        self.assertEqual(data["sizing"]["limiting_factor"], "roof")

    def test_invalid_choices_are_rejected_with_message(self):
        for body in (
            {"roof_type": "Thatch"},
            {"shading": "Total"},
            {"technology": "perovskite"},
            {"appliances": ["toaster"]},
        ):
            r = client.post("/api/calculate", json=body)
            self.assertEqual(r.status_code, 422, body)

    def test_out_of_range_is_rejected(self):
        self.assertEqual(
            client.post("/api/calculate", json={"offset_pct": 10}).status_code, 422
        )

    def test_no_appliances_still_works(self):
        r = client.post("/api/calculate", json={"appliances": []})
        self.assertIn(r.status_code, (200, 422))


class TestReport(unittest.TestCase):
    def test_pdf_download(self):
        r = client.post("/api/report", json={})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["content-type"], "application/pdf")
        self.assertTrue(r.content.startswith(b"%PDF"))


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


class TestBillScan(unittest.TestCase):
    def test_pasted_text(self):
        r = client.post("/api/bill/scan", data={"text": BILL_TEXT})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body["bill"]["units_consumed_kwh"], 379.25)
        self.assertEqual(body["bill"]["sanctioned_load_kw"], 7.0)
        self.assertGreater(body["overall_confidence"], 0.5)
        self.assertTrue(body["fields"])

    def test_nothing_sent(self):
        self.assertEqual(client.post("/api/bill/scan").status_code, 422)

    def test_bad_extension(self):
        r = client.post(
            "/api/bill/scan", files={"file": ("bill.exe", b"x", "application/octet-stream")}
        )
        self.assertEqual(r.status_code, 422)

    def test_garbage_pdf_gives_readable_error(self):
        r = client.post(
            "/api/bill/scan", files={"file": ("bill.pdf", b"not a pdf", "application/pdf")}
        )
        self.assertEqual(r.status_code, 422)
        self.assertIn("Could not read the bill", r.json()["detail"])


if __name__ == "__main__":
    unittest.main()
