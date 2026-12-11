"""A typical day for a Vadodara home, in half-hour steps (F39-F41).

The load-shifting guide needs two curves for every month: how much sun there
is at each half hour, and when the house normally uses power. Neither is
measured for the person's own home, so both are built from physics and survey
evidence and clearly labelled as typical.

F39 Sun position        solar noon, day length, and the clear-sky shape
                        ``cos(zenith) ** 1.2`` for Vadodara's latitude and
                        longitude, normalised so a day adds up to 1.
F40 Two kinds of day    a clear day and a cloudy day, mixed by the month's
                        clear-day share, so a monsoon month is weak *and*
                        unreliable. The mix keeps the monthly generation that
                        the sizing engine already forecast.
F41 Home demand shape   a 24-hour weighting for "mostly home", "sometimes
                        home" and "out in the day", tilted for the season.

Evidence used for the shapes (details in ``docs/LOAD-SHIFTING.md``):
- India's summer demand peaks around 8 pm and stays high through the night
  because of air conditioning (IEA, 2026).
- Winter peaks in the morning, roughly 6:30-10:30, from geysers and cooking
  (Indian household monitoring study, 2023).
- Households that are out in the day have a flat, low daytime load: fridge,
  standby and fans.
"""

from __future__ import annotations

import math

from .irradiance import MONTH_DAYS, MONTHLY_PSH

#: Vadodara.
LATITUDE_DEG = 22.31
LONGITUDE_DEG = 73.18
#: India Standard Time meridian.
STANDARD_MERIDIAN_DEG = 82.5

SLOTS_PER_DAY = 48
SLOT_HOURS = 0.5

MONTHS: tuple[str, ...] = tuple(MONTHLY_PSH)

#: Share of days in each month that are mostly clear (Jan..Dec). The rest are
#: cloudy. Rough Vadodara climatology: a clear dry season, a cloudy monsoon.
CLEAR_DAY_SHARE: tuple[float, ...] = (
    0.88, 0.90, 0.88, 0.85, 0.70, 0.35, 0.15, 0.15, 0.35, 0.70, 0.88, 0.90,
)
#: A cloudy day makes about this fraction of a clear day's energy.
CLOUDY_DAY_OUTPUT = 0.35

#: Used to convert a month index into a day of the year (mid-month).
_MID_DAY_OF_YEAR = (17, 46, 75, 105, 135, 162, 198, 228, 258, 288, 318, 344)


def _declination_deg(day_of_year: int) -> float:
    return 23.45 * math.sin(math.radians(360.0 / 365.0 * (284 + day_of_year)))


def _equation_of_time_min(day_of_year: int) -> float:
    b = math.radians(360.0 / 365.0 * (day_of_year - 81))
    return 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)


def solar_noon_hour(month_index: int) -> float:
    """Local clock hour (IST) of solar noon in the middle of the month."""
    n = _MID_DAY_OF_YEAR[month_index]
    return 12.0 + (STANDARD_MERIDIAN_DEG - LONGITUDE_DEG) / 15.0 - _equation_of_time_min(n) / 60.0


def daylight_hours(month_index: int) -> tuple[float, float]:
    """``(sunrise, sunset)`` in local clock hours (IST) for the middle of the month."""
    n = _MID_DAY_OF_YEAR[month_index]
    phi, delta = math.radians(LATITUDE_DEG), math.radians(_declination_deg(n))
    cos_w0 = max(-1.0, min(1.0, -math.tan(phi) * math.tan(delta)))
    half = math.degrees(math.acos(cos_w0)) / 15.0
    noon = solar_noon_hour(month_index)
    return noon - half, noon + half


def _normalised(values: list[float]) -> tuple[float, ...]:
    total = sum(values)
    if total <= 0:
        return tuple(0.0 for _ in values)
    return tuple(v / total for v in values)


def sun_shape(month_index: int, exponent: float = 1.2) -> tuple[float, ...]:
    """F39: fraction of a day's solar energy in each of the 48 half-hour slots.

    ``cos(zenith) ** exponent`` for the middle of the month, sampled at the
    centre of each slot. Sums to 1 (or all zeros if the sun never rises).
    """
    n = _MID_DAY_OF_YEAR[month_index]
    phi, delta = math.radians(LATITUDE_DEG), math.radians(_declination_deg(n))
    noon = solar_noon_hour(month_index)
    raw: list[float] = []
    for slot in range(SLOTS_PER_DAY):
        t = (slot + 0.5) * SLOT_HOURS
        omega = math.radians(15.0 * (t - noon))
        cos_z = math.sin(phi) * math.sin(delta) + math.cos(phi) * math.cos(delta) * math.cos(omega)
        raw.append(max(cos_z, 0.0) ** exponent)
    return _normalised(raw)


def day_types(month_index: int, daily_generation_kwh: float) -> tuple[tuple[str, float, tuple[float, ...]], ...]:
    """F40: ``(name, weight, kwh_per_slot)`` for a clear and a cloudy day.

    The weights are the month's clear / cloudy day shares. The two days'
    energy is scaled so that ``sum(weight x day energy)`` equals the monthly
    mean ``daily_generation_kwh``: the mix redistributes energy across days,
    it never changes the monthly total.
    """
    f = CLEAR_DAY_SHARE[month_index]
    clear_energy = daily_generation_kwh / (f + (1.0 - f) * CLOUDY_DAY_OUTPUT) if daily_generation_kwh > 0 else 0.0
    cloudy_energy = clear_energy * CLOUDY_DAY_OUTPUT
    clear = tuple(clear_energy * s for s in sun_shape(month_index, 1.2))
    cloudy = tuple(cloudy_energy * s for s in sun_shape(month_index, 0.8))
    return (("clear", f, clear), ("cloudy", 1.0 - f, cloudy))


# --- home demand ------------------------------------------------------------

#: Relative demand by hour, 00:00-23:59, for the *rest of the house* (the
#: appliances the person picked are modelled separately on top of this).
_MOSTLY_HOME = (
    2.0, 1.8, 1.7, 1.7, 1.8, 2.4, 3.6, 4.8, 5.2, 4.8, 4.2, 4.2,
    4.6, 4.4, 3.8, 3.6, 3.8, 4.6, 5.6, 6.4, 6.6, 6.0, 4.6, 3.0,
)
_OUT_IN_DAY = (
    2.3, 2.1, 2.0, 2.0, 2.2, 2.8, 4.5, 6.2, 5.8, 2.6, 2.2, 2.2,
    2.3, 2.3, 2.2, 2.2, 2.4, 3.6, 6.4, 8.2, 8.6, 7.6, 5.2, 3.2,
)
PRESENCE_LEVELS: tuple[str, ...] = ("mostly", "sometimes", "rarely")

#: Season tilt: ``(first_hour, last_hour_exclusive, multiplier)`` blocks.
_SUMMER = ((19, 24, 1.25), (0, 6, 1.25), (11, 17, 1.10))
_MONSOON = ((18, 23, 1.05),)
_WINTER = ((6, 10, 1.20), (18, 22, 1.10))


def _season(month_index: int) -> tuple[tuple[int, int, float], ...]:
    if month_index in (3, 4, 5):  # Apr-Jun
        return _SUMMER
    if month_index in (6, 7, 8):  # Jul-Sep
        return _MONSOON
    if month_index in (10, 11, 0, 1):  # Nov-Feb
        return _WINTER
    return ()  # Mar, Oct


def home_shape(month_index: int, presence: str = "sometimes", custom: tuple[float, ...] | None = None) -> tuple[float, ...]:
    """F41: fraction of the rest-of-house demand in each half-hour slot (sums to 1).

    ``custom`` is an optional 24-value hourly shape (for example read from a
    smart meter). It replaces the built-in shapes and the season tilt.
    """
    if custom is not None:
        if len(custom) != 24 or any(v < 0 for v in custom) or sum(custom) <= 0:
            raise ValueError("custom shape needs 24 non-negative hourly values that do not all equal 0")
        hourly = list(custom)
    else:
        if presence not in PRESENCE_LEVELS:
            raise ValueError(f"presence must be one of {', '.join(PRESENCE_LEVELS)}")
        if presence == "mostly":
            hourly = list(_MOSTLY_HOME)
        elif presence == "rarely":
            hourly = list(_OUT_IN_DAY)
        else:
            hourly = [(a + b) / 2.0 for a, b in zip(_MOSTLY_HOME, _OUT_IN_DAY)]
        for first, last, mult in _season(month_index):
            for h in range(first, last):
                hourly[h] *= mult
    return _normalised([hourly[slot // 2] for slot in range(SLOTS_PER_DAY)])


def hours_of(slots: list[float] | tuple[float, ...]) -> list[float]:
    """Fold 48 half-hour values into 24 hourly values (summed)."""
    return [slots[2 * h] + slots[2 * h + 1] for h in range(24)]


__all__ = [
    "CLEAR_DAY_SHARE",
    "CLOUDY_DAY_OUTPUT",
    "LATITUDE_DEG",
    "LONGITUDE_DEG",
    "MONTHS",
    "MONTH_DAYS",
    "PRESENCE_LEVELS",
    "SLOTS_PER_DAY",
    "SLOT_HOURS",
    "day_types",
    "daylight_hours",
    "home_shape",
    "hours_of",
    "solar_noon_hour",
    "sun_shape",
]
