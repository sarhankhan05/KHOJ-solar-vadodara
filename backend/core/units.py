"""Unit conventions and conversions.

Every public quantity in this project carries its unit in its name
(``kwh``, ``kwp``, ``m2``, ...). This module is the only place where raw
numbers are converted between units, following the recommendation in
``research/project-researcher/RESEARCH.md`` (section 5, risk 9: "Wp vs kWp,
units = kWh, daily vs annual PSH").

One "unit" on an Indian electricity bill is one kilowatt-hour:

    MGVCL bill: 1 unit == 1 kWh
"""

from __future__ import annotations

DAYS_PER_YEAR = 365
HOURS_PER_YEAR = DAYS_PER_YEAR * 24

#: Standard-test irradiance used to define a peak sun hour (IEC 61215 / IEC 61724).
STC_IRRADIANCE_WM2 = 1000.0


def wp_to_kwp(wp: float) -> float:
    """Convert module watt-peak to kilowatt-peak.

    >>> wp_to_kwp(330)
    0.33
    """
    return wp / 1000.0


def kwp_to_wp(kwp: float) -> float:
    """Convert kilowatt-peak to watt-peak."""
    return kwp * 1000.0


def kwh_m2_day_to_psh(kwh_m2_day: float) -> float:
    """Convert daily irradiation (kWh/m2/day) to peak sun hours.

    One peak sun hour is one hour at the standard-test irradiance of
    1000 W/m2 = 1 kWh/m2, so the numbers are equal by definition
    (NASA POWER GHI in kWh/m2/day == PSH).

    >>> kwh_m2_day_to_psh(5.41)
    5.41
    """
    return kwh_m2_day / (STC_IRRADIANCE_WM2 / 1000.0)


def psh_to_kwh_m2_day(psh: float) -> float:
    """Inverse of :func:`kwh_m2_day_to_psh`."""
    return psh * (STC_IRRADIANCE_WM2 / 1000.0)


def annual_kwh_from_monthly_kwh(monthly_kwh: float) -> float:
    """Annualise an average monthly consumption (12 equal months)."""
    return monthly_kwh * 12.0
