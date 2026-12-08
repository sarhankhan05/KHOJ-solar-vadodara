"""Tests for the downloadable PDF report."""

import importlib.util
import unittest
from dataclasses import replace

from core.degradation import get_preset, scenario_forecasts
from core.finance import (
    FinancialAssumptions,
    generation_schedule,
    run_financial_model,
)
from core.sizing import SizingInput, size_system

_HAS_REPORT_STACK = all(
    importlib.util.find_spec(name) is not None
    for name in ("reportlab", "matplotlib", "pdfplumber")
)

if _HAS_REPORT_STACK:
    from billing.bill_ocr import extract_pdf_text
    from report.pdf_builder import ReportData, build_report_pdf


@unittest.skipUnless(_HAS_REPORT_STACK, "reportlab/matplotlib/pdfplumber not installed")
class TestPdfReport(unittest.TestCase):
    def _data(self) -> "ReportData":
        sizing = size_system(
            SizingInput(
                annual_consumption_kwh=4551,
                target_offset=0.85,
                usable_roof_area_m2=105.88,
                sanctioned_load_kw=7.0,
            )
        )
        preset = get_preset("topcon")
        forecasts = scenario_forecasts(sizing.final_kwp, 5.41, 0.76, preset)
        schedule = generation_schedule(sizing.final_kwp, 5.41, 0.76, preset)
        economics = run_financial_model(
            FinancialAssumptions(
                system_kwp=sizing.final_kwp,
                annual_consumption_kwh=4551,
                generation_kwh_by_year=schedule,
                load_kw=7.0,
            )
        )
        return ReportData(
            generated_on="2026-12-07",
            monthly_consumption_kwh=379.25,
            sanctioned_load_kw=7.0,
            roof_area_m2=105.88,
            roof_type="Bare concrete",
            target_offset=0.85,
            technology_label=preset.label,
            psh=5.41,
            pr=0.76,
            sizing=sizing,
            forecasts=forecasts,
            preset=preset,
            economics=economics,
        )

    def test_report_contains_key_sections(self):
        pdf = build_report_pdf(self._data())
        self.assertTrue(pdf.startswith(b"%PDF"))
        text = extract_pdf_text(pdf)
        for needle in (
            "Vadodara Solar Sizing Report",
            "Recommended system",
            "25-year generation",
            "Economics",
            "Assumptions and sources",
            "Payback",
        ):
            self.assertIn(needle, text)

    def test_report_builds_when_payback_never_happens(self):
        economics = run_financial_model(
            FinancialAssumptions(
                system_kwp=3.0,
                annual_consumption_kwh=4551,
                generation_kwh_by_year=(0.0,) * 25,
                load_kw=7.0,
            )
        )
        data = replace(self._data(), economics=economics)
        pdf = build_report_pdf(data)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIn("never within 25 years", extract_pdf_text(pdf))


if __name__ == "__main__":
    unittest.main()
