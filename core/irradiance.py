"""Monthly solar resource for Vadodara, Gujarat.

Source
------
NASA POWER API v2.10.2, climatology 2001-2025, point 22.31 N / 73.18 E,
parameter ``ALLSKY_SFC_SW_DWN`` (global horizontal irradiance, GHI).
Snapshot fetched 6 December 2026 by the project research agent.

Units: kWh/m2/day, which is numerically equal to peak sun hours (PSH) on a
horizontal plane at standard-test irradiance (see ``core.units``).

Cross-check
-----------
IMD Baroda reports an annual GHI of 5.55 kWh/m2/day (domain research report).
The 5.41 vs 5.55 difference (~2.5 %) is inside the resource uncertainty and is
documented in ``research/CONSOLIDATED-RESEARCH-PLAN.md`` section 2.

Contract
--------
PSH here is **horizontal** GHI. Tilt gain (~5 % at 12-15 deg) is absorbed into
the calibrated performance ratio (PR), not multiplied in separately. Never mix
a tilt-adjusted PSH with the same PR: it double-counts the gain.
"""

from __future__ import annotations

from .units import DAYS_PER_YEAR

#: NASA POWER monthly GHI climatology (kWh/m2/day == PSH), Vadodara.
MONTHLY_PSH: dict[str, float] = {
    "Jan": 4.66,
    "Feb": 5.58,
    "Mar": 6.58,
    "Apr": 7.29,
    "May": 7.51,
    "Jun": 5.95,
    "Jul": 4.17,
    "Aug": 3.93,
    "Sep": 4.84,
    "Oct": 5.46,
    "Nov": 4.70,
    "Dec": 4.33,
}

#: Days per month in a non-leap year, used to weight the monthly averages.
MONTH_DAYS: dict[str, int] = {
    "Jan": 31, "Feb": 28, "Mar": 31, "Apr": 30, "May": 31, "Jun": 30,
    "Jul": 31, "Aug": 31, "Sep": 30, "Oct": 31, "Nov": 30, "Dec": 31,
}


def annual_average_psh() -> float:
    """Day-weighted annual average PSH for Vadodara.

    ``sum(PSH_m x days_m) / 365`` over the twelve months. This is the default
    ``PSH_Vadodara`` used by the sizing engine (5.41 kWh/m2/day).
    """
    total = sum(MONTHLY_PSH[m] * MONTH_DAYS[m] for m in MONTHLY_PSH)
    return total / DAYS_PER_YEAR


def monthly_energy_share() -> dict[str, float]:
    """Fraction of annual generation expected in each month.

    Proportional to ``PSH_m x days_m`` (first-order seasonal shape; the
    temperature and monsoon derates are applied later by the losses model).
    Used by the financial engine for month-by-month net metering.
    """
    weighted = {m: MONTHLY_PSH[m] * MONTH_DAYS[m] for m in MONTHLY_PSH}
    total = sum(weighted.values())
    return {m: w / total for m, w in weighted.items()}
