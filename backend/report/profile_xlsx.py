"""Excel export of the hour-by-hour load-shifting plan (optional download)."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

_HEAD = PatternFill("solid", fgColor="0E2247")
_HEAD_FONT = Font(bold=True, color="FFFFFF")


def _sheet(ws, header: list[str], rows: list[list[Any]]) -> None:
    ws.append(header)
    for cell in ws[1]:
        cell.fill, cell.font = _HEAD, _HEAD_FONT
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for row in rows:
        ws.append(row)
    for i, col in enumerate(ws.columns, start=1):
        width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
        ws.column_dimensions[get_column_letter(i)].width = min(max(width + 2, 12), 60)
    ws.freeze_panes = "A2"


def build_profile_xlsx(profile: dict[str, Any]) -> bytes:
    """``profile`` is the dict returned by ``api.service.load_profile``."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    s = profile["summary"]
    _sheet(
        ws,
        ["Item", "Value"],
        [
            ["Period", profile["period"]],
            ["Daily consumption (kWh)", round(profile["daily_consumption_kwh"], 2)],
            ["Daily solar generation (kWh)", round(profile["daily_generation_kwh"], 2)],
            ["Shiftable energy (kWh/day)", round(s["shiftable_kwh_per_day"], 2)],
            ["Placed in solar hours (kWh/day)", round(s["placed_kwh_per_day"], 2)],
            ["Did not fit (kWh/day)", round(s["unplaced_kwh_per_day"], 2)],
            ["Solar used at home before (%)", _r(s["self_consumption_before_pct"])],
            ["Solar used at home after (%)", _r(s["self_consumption_after_pct"])],
            ["Money value of shifting (Rs/year)", round(profile["money"]["annual_value_inr"])],
            ["Bill reduction (%)", _r(profile["money"]["bill_reduction_pct"])],
            *[["Note", n] for n in profile["notes"]],
        ],
    )
    _sheet(
        wb.create_sheet("Hourly"),
        [
            "Hour", "Home demand (kWh)", "Solar (kWh)", "Shifted in (kWh)", "Demand after (kWh)",
            "Grid import before (kWh)", "Grid import after (kWh)",
            "Exported before (kWh)", "Exported after (kWh)",
        ],
        [
            [r["label"], *[round(r[k], 3) for k in (
                "demand_kwh", "solar_kwh", "shifted_in_kwh", "demand_after_kwh",
                "import_before_kwh", "import_after_kwh", "export_before_kwh", "export_after_kwh",
            )]]
            for r in profile["rows"]
        ],
    )
    _sheet(
        wb.create_sheet("Schedule"),
        ["Appliance", "Energy to move (kWh/day)", "Run between", "Placed (kWh)", "Did not fit (kWh)"],
        [
            [a["label"], round(a["kwh_per_day"], 2), a["best_window"] or "no free solar hours",
             round(a["placed_kwh"], 2), round(a["unplaced_kwh"], 2)]
            for a in profile["schedule"]
        ],
    )
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _r(v: float | None) -> float | str:
    return "n/a" if v is None else round(v, 1)
