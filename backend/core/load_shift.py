"""Load-shifting value for a residential prosumer under Gujarat net metering.

Why this is not simply "shift X kWh and save X x tariff"
--------------------------------------------------------
Under Gujarat's billing-cycle net metering, imports and exports are netted
each month. Moving an appliance from the evening into the solar window does
**not** change the monthly net energy - so it saves nothing on a bill that has
no surplus. What it can do is:

1. **Avoid exporting surplus units** at the surplus rate (Rs 2.25/kWh) and
   self-consume them instead, worth the marginal slab rate
   (Rs 6.46-9.04/kWh). Gain = marginal - export.
2. **Earn the smart-meter time-of-use concession** (Rs 0.60/unit off for
   consumption between 11:00 and 17:00), when there is no surplus to
   arbitrage.

Formulas (see ``docs/FORMULAS.md``)
-----------------------------------
F19 Shiftable energy per day: ``sum(uses/day x kWh/use x shift_share)``
F20 Annual shifted energy:   ``F19 x 365``
F21 Annual export:           ``sum(max(G x share_m - C/12, 0))`` over months
F22 Avoided export:          ``min(F20, F21)``
F23 Annual value:            ``avoided x (marginal - export)
                              + (F20 - avoided) x ToU``
F24 Bill reduction:          ``value / baseline_annual_bill``

References
----------
- Marginal slab rates and the ToU concession: GERC FY2026-27 tariff order,
  summarised in ``core/tariff.py`` and the domain research report.
- Surplus export at Rs 2.25/kWh: GERC net-metering rules (see
  ``research/CONSOLIDATED-RESEARCH-PLAN.md`` section 5).
- The "22 % reduction" blueprint claim is reproduced by the model, not
  assumed: it only holds for a household with a large export surplus.
"""

from __future__ import annotations

from dataclasses import dataclass

from .irradiance import MONTHLY_PSH, monthly_energy_share

MONTHS: tuple[str, ...] = tuple(MONTHLY_PSH)


@dataclass(frozen=True)
class Appliance:
    """A residential load that can be moved into the solar window."""

    key: str
    label: str
    kwh_per_use: float
    typical_uses_per_day: float


#: Typical appliance energy use (conservative domestic values).
APPLIANCES: tuple[Appliance, ...] = (
    Appliance("washing_machine", "Washing machine", 0.50, 1.0),
    Appliance("dishwasher", "Dishwasher", 1.20, 1.0),
    Appliance("water_heater", "Water heater / geyser", 2.00, 1.0),
    Appliance("ac_precool", "AC pre-cooling (2 h)", 1.50, 2.0),
    Appliance("ev_charging", "EV charging", 7.50, 0.3),
)

_APPLIANCE_BY_KEY: dict[str, Appliance] = {a.key: a for a in APPLIANCES}


def get_appliance(key: str) -> Appliance:
    """Look up an appliance by key."""
    try:
        return _APPLIANCE_BY_KEY[key]
    except KeyError as exc:
        options = ", ".join(sorted(_APPLIANCE_BY_KEY))
        raise KeyError(f"unknown appliance {key!r}; choose one of: {options}") from exc


@dataclass(frozen=True)
class ApplianceShift:
    """How much of one appliance's daily use is moved into solar hours."""

    appliance_key: str
    uses_per_day: float
    shift_share: float  # 0-1

    def __post_init__(self) -> None:
        get_appliance(self.appliance_key)
        if self.uses_per_day < 0:
            raise ValueError("uses_per_day must be >= 0")
        if not 0 <= self.shift_share <= 1:
            raise ValueError("shift_share must be in [0, 1]")


@dataclass(frozen=True)
class LoadShiftInput:
    """Household context needed to value a load shift."""

    shifts: tuple[ApplianceShift, ...]
    annual_generation_kwh: float
    annual_consumption_kwh: float
    marginal_rate_inr: float
    export_rate_inr: float = 2.25
    baseline_annual_bill_inr: float | None = None
    tou_concession_inr_per_kwh: float = 0.0
    days_per_year: int = 365

    def __post_init__(self) -> None:
        if self.annual_generation_kwh < 0 or self.annual_consumption_kwh < 0:
            raise ValueError("annual energy values must be >= 0")
        if self.marginal_rate_inr < 0 or self.export_rate_inr < 0:
            raise ValueError("rates must be >= 0")
        if self.baseline_annual_bill_inr is not None and self.baseline_annual_bill_inr < 0:
            raise ValueError("baseline_annual_bill_inr must be >= 0")
        if self.tou_concession_inr_per_kwh < 0:
            raise ValueError("tou_concession_inr_per_kwh must be >= 0")
        if self.days_per_year < 1:
            raise ValueError("days_per_year must be >= 1")


@dataclass(frozen=True)
class LoadShiftResult:
    """Value of the proposed load shift."""

    shiftable_kwh_per_day: float
    annual_shifted_kwh: float
    annual_export_kwh: float
    avoided_export_kwh: float
    arbitrage_value_inr: float
    tou_value_inr: float
    annual_value_inr: float
    bill_reduction_pct: float | None
    notes: tuple[str, ...]


def shiftable_kwh_per_day(shifts: tuple[ApplianceShift, ...]) -> float:
    """F19: energy moved into the solar window on an average day."""
    return sum(
        get_appliance(shift.appliance_key).kwh_per_use
        * shift.uses_per_day
        * shift.shift_share
        for shift in shifts
    )


def annual_export_kwh(
    annual_generation_kwh: float, annual_consumption_kwh: float
) -> float:
    """F21: annual exported energy using the monthly netting rule.

    Surplus is computed month by month with the NASA POWER seasonal shape,
    because a household can export in May even when annual generation is
    below annual consumption.
    """
    shares = monthly_energy_share()
    monthly_consumption = annual_consumption_kwh / 12.0
    return sum(
        max(annual_generation_kwh * shares[month] - monthly_consumption, 0.0)
        for month in MONTHS
    )


def estimate_load_shift(inputs: LoadShiftInput) -> LoadShiftResult:
    """F19-F24: value a load shift honestly under monthly net metering."""
    daily = shiftable_kwh_per_day(inputs.shifts)
    annual_shifted = daily * inputs.days_per_year
    export = annual_export_kwh(
        inputs.annual_generation_kwh, inputs.annual_consumption_kwh
    )
    avoided_export = min(annual_shifted, export)
    arbitrage = avoided_export * max(
        inputs.marginal_rate_inr - inputs.export_rate_inr, 0.0
    )
    remaining = annual_shifted - avoided_export
    tou_value = remaining * inputs.tou_concession_inr_per_kwh
    annual_value = arbitrage + tou_value

    bill_reduction_pct = (
        annual_value / inputs.baseline_annual_bill_inr * 100.0
        if inputs.baseline_annual_bill_inr
        else None
    )

    notes: list[str] = []
    if annual_shifted <= 0:
        notes.append("Select at least one appliance and a non-zero shift share.")
    elif export <= 0:
        notes.append(
            "No monthly export surplus: under net metering, load shifting saves "
            "only through the time-of-use concession."
        )
    elif avoided_export < annual_shifted:
        notes.append(
            f"Only {avoided_export:,.0f} of {annual_shifted:,.0f} shifted kWh "
            "displace export; the rest earns only the ToU concession."
        )
    else:
        notes.append(
            "Every shifted kWh displaces surplus export and is valued at the "
            "marginal slab rate instead."
        )
    if inputs.tou_concession_inr_per_kwh == 0 and remaining > 0:
        notes.append(
            "A smart meter with the 11:00-17:00 ToU concession would add value "
            "for the remaining shifted units."
        )

    return LoadShiftResult(
        shiftable_kwh_per_day=daily,
        annual_shifted_kwh=annual_shifted,
        annual_export_kwh=export,
        avoided_export_kwh=avoided_export,
        arbitrage_value_inr=arbitrage,
        tou_value_inr=tou_value,
        annual_value_inr=annual_value,
        bill_reduction_pct=bill_reduction_pct,
        notes=tuple(notes),
    )


__all__ = [
    "APPLIANCES",
    "Appliance",
    "ApplianceShift",
    "LoadShiftInput",
    "LoadShiftResult",
    "annual_export_kwh",
    "estimate_load_shift",
    "get_appliance",
    "shiftable_kwh_per_day",
]
