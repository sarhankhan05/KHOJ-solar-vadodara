"""Tests for survey loading, validation and PR calibration."""

import unittest

import pandas as pd

from survey.calibration import (
    DEFAULT_PSH,
    NEW_SYSTEM_PR_BONUS,
    calibrate,
    site_metrics,
)
from survey.loader import COLUMN_MAP, parse_survey_frame


def _base_row(**overrides):
    row = {label: None for label in COLUMN_MAP.values()}
    row.update(
        {
            "Name": "site-1",
            "Location ID (Latitude, Longitude)": "22.295204,73.160482",
            "System Age (Years)": 7.0,
            "Sanctioned Load (kW)": 7.0,
            "Avg Monthly Units (kWh)": 379.25,
            "Usable Roof Area (meter-sqaure)": 105.88,
            "Shading Level": "None",
            "Panel Type": "Mono",
            "Total Panel Count": 10,
            "Single Panel Wattage (Wp)": 330,
            "Temp Coeff Pmax(%/C)": "-0.42",
            "POA Irradiance (W/m2)": 708,
            "Reflected Irrad. (W/m2)": 0,
            "Panel Tilt Angle": 12.8,
            "Azimuth Compass": 358,
            "Panel Surface Temp (C)": "36.4",
            "Ambient Air Temp (C)": 29.0,
            "Live AC Power (kW)": 1.86,
            "Lifetime E-Total (kWh)": "34,026",
        }
    )
    row.update(overrides)
    return row


class TestSurveyLoader(unittest.TestCase):
    def test_parses_formatted_cells(self):
        survey = parse_survey_frame(pd.DataFrame([_base_row()]))
        record = survey.records[0]
        self.assertEqual(record.site_id, "site-1")
        self.assertAlmostEqual(record.latitude, 22.295204)
        self.assertAlmostEqual(record.longitude, 73.160482)
        self.assertAlmostEqual(record.lifetime_kwh, 34026)
        self.assertAlmostEqual(record.temp_coeff_pmax_pct_c, -0.42)
        self.assertAlmostEqual(record.dc_kwp, 3.3)
        self.assertEqual(survey.issues, ())

    def test_location_outside_vadodara_is_an_error(self):
        survey = parse_survey_frame(
            pd.DataFrame([_base_row(**{"Location ID (Latitude, Longitude)": "28.61,77.20"})])
        )
        self.assertTrue(
            any(issue.field == "lat_lon" and issue.severity == "error" for issue in survey.issues)
        )

    def test_duplicate_site_id_warns(self):
        survey = parse_survey_frame(pd.DataFrame([_base_row(), _base_row()]))
        self.assertTrue(
            any(issue.field == "site_id" and issue.severity == "warning" for issue in survey.issues)
        )

    def test_missing_shading_is_flagged(self):
        survey = parse_survey_frame(pd.DataFrame([_base_row(**{"Shading Level": None})]))
        self.assertTrue(any(issue.field == "shading_level" for issue in survey.issues))

    def test_unicode_minus_is_parsed(self):
        survey = parse_survey_frame(
            pd.DataFrame([_base_row(**{"Temp Coeff Pmax(%/C)": "\u22120.35"})])
        )
        self.assertAlmostEqual(survey.records[0].temp_coeff_pmax_pct_c, -0.35)


class TestSiteMetrics(unittest.TestCase):
    def _record(self, **overrides):
        survey = parse_survey_frame(pd.DataFrame([_base_row(**overrides)]))
        return survey.records[0]

    def test_energy_and_snapshot_pr(self):
        metrics = site_metrics(self._record(), DEFAULT_PSH)
        self.assertAlmostEqual(metrics.pr_energy, 0.746, places=3)
        self.assertAlmostEqual(metrics.pr_snapshot, 0.796, places=3)
        self.assertAlmostEqual(metrics.pr_snapshot_temp_corrected, 0.836, places=3)
        self.assertTrue(metrics.usable)
        # 0.090 gap is below the 0.10 review threshold.
        self.assertNotIn("snapshot_mismatch", metrics.flags)

    def test_snapshot_mismatch_is_flagged(self):
        metrics = site_metrics(
            self._record(**{"Live AC Power (kW)": 1.0}), DEFAULT_PSH
        )
        self.assertIn("snapshot_mismatch", metrics.flags)

    def test_low_poa_is_flagged(self):
        metrics = site_metrics(self._record(**{"POA Irradiance (W/m2)": 120}), DEFAULT_PSH)
        self.assertIn("low_poa_snapshot", metrics.flags)
        self.assertIsNone(metrics.pr_snapshot)

    def test_pr_out_of_range_is_unusable(self):
        metrics = site_metrics(self._record(**{"Lifetime E-Total (kWh)": "250,000"}), DEFAULT_PSH)
        self.assertIn("pr_out_of_range", metrics.flags)
        self.assertFalse(metrics.usable)


class TestCalibration(unittest.TestCase):
    def test_median_ci_and_default(self):
        good = _base_row()
        corrupt = _base_row(
            **{
                "Name": "site-2",
                "Lifetime E-Total (kWh)": "250,000",
            }
        )
        survey = parse_survey_frame(pd.DataFrame([good, corrupt]))
        result = calibrate(survey, psh=DEFAULT_PSH, resamples=500, seed=1)
        self.assertEqual(result.n_sites, 2)
        self.assertEqual(result.n_used, 1)
        self.assertAlmostEqual(result.pr_median, 0.746, places=3)
        self.assertAlmostEqual(
            result.pr_default, round(0.746 + NEW_SYSTEM_PR_BONUS, 2), places=2
        )
        self.assertLessEqual(result.pr_ci95[0], result.pr_ci95[1])

    def test_no_usable_sites_raises(self):
        corrupt = _base_row(**{"Lifetime E-Total (kWh)": "250,000"})
        survey = parse_survey_frame(pd.DataFrame([corrupt]))
        with self.assertRaises(ValueError):
            calibrate(survey)


if __name__ == "__main__":
    unittest.main()
