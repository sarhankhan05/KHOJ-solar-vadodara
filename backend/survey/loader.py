"""Load and validate the Phase 1 Microsoft Forms survey workbook.

The workbook is a Forms export: one row per site, one column per question,
with human-formatted cells ("34,026", "-0.42", "22.295204,73.160482").
This module normalises the columns, parses each value to a typed
:class:`SiteRecord`, and records every range/cross-field problem as a
:class:`SurveyIssue` instead of silently dropping rows.

Ranges and cross-field rules follow
``research/project-researcher/RESEARCH.md`` section 4.2.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

#: Canonical field -> survey column label (after normalising NBSP/whitespace).
COLUMN_MAP: dict[str, str] = {
    "site_id": "Name",
    "lat_lon": "Location ID (Latitude, Longitude)",
    "sky_weather": "Sky Weather",
    "system_age_years": "System Age (Years)",
    "sanctioned_load_kw": "Sanctioned Load (kW)",
    "connection_phase": "Connection Phase",
    "avg_monthly_units_kwh": "Avg Monthly Units (kWh)",
    "usable_roof_area_m2": "Usable Roof Area (meter-sqaure)",
    "roof_surface_type": "Roof Surface Type",
    "shading_level": "Shading Level",
    "panel_type": "Panel Type",
    "brand_model": "Brand and Model",
    "panel_count": "Total Panel Count",
    "panel_wp": "Single Panel Wattage (Wp)",
    "temp_coeff_pmax_pct_c": "Temp Coeff Pmax(%/C)",
    "soiling_level": "Soiling / Dust Level",
    "poa_wm2": "POA Irradiance (W/m2)",
    "reflected_wm2": "Reflected Irrad. (W/m2)",
    "tilt_deg": "Panel Tilt Angle",
    "azimuth_deg": "Azimuth Compass",
    "panel_surface_temp_c": "Panel Surface Temp (C)",
    "ambient_temp_c": "Ambient Air Temp (C)",
    "inverter_live_ac_kw": "Live AC Power (kW)",
    "lifetime_kwh": "Lifetime E-Total (kWh)",
}

#: Plausible ranges for numeric fields (field, severity defaults to "error").
RANGES: dict[str, tuple[float, float]] = {
    "system_age_years": (0.0, 30.0),
    "sanctioned_load_kw": (0.5, 15.0),
    "avg_monthly_units_kwh": (0.0, 5_000.0),
    "usable_roof_area_m2": (10.0, 1_000.0),
    "panel_count": (1.0, 200.0),
    "panel_wp": (100.0, 700.0),
    "temp_coeff_pmax_pct_c": (-0.60, -0.20),
    "poa_wm2": (0.0, 1_200.0),
    "reflected_wm2": (0.0, 600.0),
    "tilt_deg": (0.0, 60.0),
    "azimuth_deg": (0.0, 360.0),
    "panel_surface_temp_c": (-5.0, 90.0),
    "ambient_temp_c": (0.0, 55.0),
    "inverter_live_ac_kw": (0.0, 50.0),
    "lifetime_kwh": (0.0, 1_000_000.0),
}

#: Vadodara bounding box for the collected coordinates.
LATITUDE_RANGE = (21.9, 22.6)
LONGITUDE_RANGE = (72.8, 73.5)


@dataclass(frozen=True)
class SiteRecord:
    """One surveyed site, typed and normalised."""

    site_id: str
    row_number: int
    latitude: float | None
    longitude: float | None
    sky_weather: str | None
    system_age_years: float | None
    sanctioned_load_kw: float | None
    connection_phase: str | None
    avg_monthly_units_kwh: float | None
    usable_roof_area_m2: float | None
    roof_surface_type: str | None
    shading_level: str | None
    panel_type: str | None
    brand_model: str | None
    panel_count: int | None
    panel_wp: float | None
    temp_coeff_pmax_pct_c: float | None
    soiling_level: str | None
    poa_wm2: float | None
    reflected_wm2: float | None
    tilt_deg: float | None
    azimuth_deg: float | None
    panel_surface_temp_c: float | None
    ambient_temp_c: float | None
    inverter_live_ac_kw: float | None
    lifetime_kwh: float | None

    @property
    def dc_kwp(self) -> float | None:
        """Installed DC capacity from the panel count and wattage."""
        if self.panel_count and self.panel_wp:
            return self.panel_count * self.panel_wp / 1000.0
        return None


@dataclass(frozen=True)
class SurveyIssue:
    """A validation problem for one site and field."""

    site_id: str
    field: str
    severity: str  # "error" | "warning"
    message: str


@dataclass(frozen=True)
class SurveyData:
    """All parsed sites plus the validation issues."""

    records: tuple[SiteRecord, ...]
    issues: tuple[SurveyIssue, ...]
    source_name: str

    @property
    def n_sites(self) -> int:
        return len(self.records)


def _to_float(value: Any) -> float | None:
    """Parse a Forms cell to float, tolerating commas, units and blanks."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "").replace("\u2212", "-")
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    return float(match.group()) if match else None


def _to_text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    text = str(value).strip()
    return text or None


def _parse_lat_lon(value: Any) -> tuple[float | None, float | None]:
    if value is None:
        return None, None
    numbers = re.findall(r"[-+]?\d+(?:\.\d+)?", str(value))
    if len(numbers) < 2:
        return None, None
    return float(numbers[0]), float(numbers[1])


def _normalise_columns(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame.columns = [
        str(column).replace("\xa0", " ").strip() for column in frame.columns
    ]
    return frame


def _row_values(row: pd.Series) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for field, label in COLUMN_MAP.items():
        values[field] = row[label] if label in row.index else None
    return values


def parse_survey_frame(
    frame: pd.DataFrame, source_name: str = "survey"
) -> SurveyData:
    """Parse and validate a survey DataFrame."""
    frame = _normalise_columns(frame)
    records: list[SiteRecord] = []
    issues: list[SurveyIssue] = []
    seen_ids: dict[str, int] = {}

    for index, row in frame.iterrows():
        values = _row_values(row)
        site_id = _to_text(values["site_id"]) or f"row-{index + 2}"
        latitude, longitude = _parse_lat_lon(values["lat_lon"])
        panel_count_raw = _to_float(values["panel_count"])

        record = SiteRecord(
            site_id=site_id,
            row_number=int(index) + 2,  # Excel row (header is row 1)
            latitude=latitude,
            longitude=longitude,
            sky_weather=_to_text(values["sky_weather"]),
            system_age_years=_to_float(values["system_age_years"]),
            sanctioned_load_kw=_to_float(values["sanctioned_load_kw"]),
            connection_phase=_to_text(values["connection_phase"]),
            avg_monthly_units_kwh=_to_float(values["avg_monthly_units_kwh"]),
            usable_roof_area_m2=_to_float(values["usable_roof_area_m2"]),
            roof_surface_type=_to_text(values["roof_surface_type"]),
            shading_level=_to_text(values["shading_level"]),
            panel_type=_to_text(values["panel_type"]),
            brand_model=_to_text(values["brand_model"]),
            panel_count=int(panel_count_raw) if panel_count_raw is not None else None,
            panel_wp=_to_float(values["panel_wp"]),
            temp_coeff_pmax_pct_c=_to_float(values["temp_coeff_pmax_pct_c"]),
            soiling_level=_to_text(values["soiling_level"]),
            poa_wm2=_to_float(values["poa_wm2"]),
            reflected_wm2=_to_float(values["reflected_wm2"]),
            tilt_deg=_to_float(values["tilt_deg"]),
            azimuth_deg=_to_float(values["azimuth_deg"]),
            panel_surface_temp_c=_to_float(values["panel_surface_temp_c"]),
            ambient_temp_c=_to_float(values["ambient_temp_c"]),
            inverter_live_ac_kw=_to_float(values["inverter_live_ac_kw"]),
            lifetime_kwh=_to_float(values["lifetime_kwh"]),
        )
        records.append(record)
        issues.extend(_validate_record(record))

        if site_id in seen_ids:
            issues.append(
                SurveyIssue(
                    site_id,
                    "site_id",
                    "warning",
                    f"Duplicate site id (rows {seen_ids[site_id]} and {record.row_number}).",
                )
            )
        else:
            seen_ids[site_id] = record.row_number

    return SurveyData(
        records=tuple(records), issues=tuple(issues), source_name=source_name
    )


def _validate_record(record: SiteRecord) -> list[SurveyIssue]:
    issues: list[SurveyIssue] = []

    def add(field: str, severity: str, message: str) -> None:
        issues.append(SurveyIssue(record.site_id, field, severity, message))

    for field, (low, high) in RANGES.items():
        value = getattr(record, field)
        if value is None:
            continue
        if not low <= value <= high:
            add(field, "error", f"{value:g} is outside the plausible {low:g}-{high:g} range.")

    if record.latitude is None or record.longitude is None:
        add("lat_lon", "error", "Latitude/longitude could not be parsed.")
    else:
        if not LATITUDE_RANGE[0] <= record.latitude <= LATITUDE_RANGE[1]:
            add("lat_lon", "error", f"Latitude {record.latitude} is outside Vadodara.")
        if not LONGITUDE_RANGE[0] <= record.longitude <= LONGITUDE_RANGE[1]:
            add("lat_lon", "error", f"Longitude {record.longitude} is outside Vadodara.")

    dc_kwp = record.dc_kwp
    if dc_kwp and record.inverter_live_ac_kw is not None:
        if record.inverter_live_ac_kw > 1.2 * dc_kwp:
            add(
                "inverter_live_ac_kw",
                "warning",
                f"Live AC {record.inverter_live_ac_kw:g} kW exceeds 1.2 x DC "
                f"({1.2 * dc_kwp:.2f} kW).",
            )
    if (
        dc_kwp
        and record.system_age_years
        and record.lifetime_kwh is not None
        and record.avg_monthly_units_kwh
    ):
        lifetime_annual = record.lifetime_kwh / record.system_age_years
        bill_annual = record.avg_monthly_units_kwh * 12
        if bill_annual > 0 and abs(lifetime_annual - bill_annual) > 0.25 * bill_annual:
            add(
                "lifetime_kwh",
                "warning",
                f"Lifetime-based annual {lifetime_annual:,.0f} kWh differs from the "
                f"bill-based {bill_annual:,.0f} kWh by more than 25%.",
            )
    if (
        record.panel_surface_temp_c is not None
        and record.ambient_temp_c is not None
        and record.panel_surface_temp_c < record.ambient_temp_c
    ):
        add(
            "panel_surface_temp_c",
            "warning",
            "Panel surface temperature is below ambient air temperature.",
        )
    if record.shading_level is None:
        add("shading_level", "warning", "Shading level was left blank.")
    return issues


def load_survey(path: str | Path) -> SurveyData:
    """Read the survey workbook and return typed records plus issues."""
    path = Path(path)
    frame = pd.read_excel(path)
    return parse_survey_frame(frame, source_name=path.name)


__all__ = [
    "COLUMN_MAP",
    "LATITUDE_RANGE",
    "LONGITUDE_RANGE",
    "RANGES",
    "SiteRecord",
    "SurveyData",
    "SurveyIssue",
    "load_survey",
    "parse_survey_frame",
]
