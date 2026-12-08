"""MGVCL urban residential tariff (GERC), FY 2026-27.

Sources
-------
- GERC MGVCL Tariff Order FY2026-27 (25 March 2026, effective 1 April 2026),
  as summarised in ``research/domain-researcher`` section 5.1 and
  ``research/project-researcher/RESEARCH.md`` section 3.3.
- Urban residential (RGP) energy slabs: Rs 3.05 / 3.50 / 4.15 / 5.20 per kWh
  for 0-50 / 51-100 / 101-250 / 251+ units.
- Fixed charges: Rs 15 / 25 / 45 / 70 per month for <=2 / 2-4 / 4-6 / >6 kW.
- FPPPA: Rs 2.45 per unit plus 3.99 % (July-September 2026; revised quarterly).
- Electricity duty: 15 % urban.

Assumption to verify
--------------------
The order publishes the FPPPA rate and the duty separately. This module
applies the 3.99 % to the energy charge and the 15 % duty to
(energy + FPPPA). The fixed charge is added after duty and is never offset by
solar export (GERC net-metering rule). Re-verify with the current MGVCL bill
before submission; every constant is in one place so it is easy to update.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class TariffConfig:
    """A dated, editable snapshot of the residential tariff."""

    #: ``(upper_limit_kwh, rate_inr_per_kwh)``, upper limit inclusive.
    energy_slabs: tuple[tuple[float, float], ...]
    #: ``(upper_limit_kw, fixed_charge_inr_per_month)``.
    fixed_charge_slabs: tuple[tuple[float, float], ...]
    fpppa_inr_per_kwh: float = 2.45
    fpppa_pct: float = 0.0399
    duty_rate: float = 0.15


#: GERC FY2026-27 urban residential tariff.
DEFAULT_TARIFF = TariffConfig(
    energy_slabs=((50.0, 3.05), (100.0, 3.50), (250.0, 4.15), (math.inf, 5.20)),
    fixed_charge_slabs=((2.0, 15.0), (4.0, 25.0), (6.0, 45.0), (math.inf, 70.0)),
)


@dataclass(frozen=True)
class BillBreakdown:
    """One month of MGVCL charges, before and after solar is applied."""

    units_kwh: float
    energy_inr: float
    fpppa_inr: float
    duty_inr: float
    fixed_inr: float
    total_inr: float


def energy_charge_inr(units_kwh: float, tariff: TariffConfig = DEFAULT_TARIFF) -> float:
    """Telescopic slab energy charge (GERC F8 in docs/FORMULAS.md).

    Each slab is charged at its own rate; the sum is the energy charge.
    """
    if units_kwh < 0:
        raise ValueError("units_kwh must be >= 0")
    charge = 0.0
    previous_limit = 0.0
    for upper_limit, rate in tariff.energy_slabs:
        band = min(units_kwh, upper_limit) - previous_limit
        if band > 0:
            charge += band * rate
        if units_kwh <= upper_limit:
            break
        previous_limit = upper_limit
    return charge


def fixed_charge_inr(load_kw: float, tariff: TariffConfig = DEFAULT_TARIFF) -> float:
    """Monthly fixed charge for a sanctioned load (GERC F9)."""
    if load_kw <= 0:
        raise ValueError("load_kw must be > 0")
    for upper_limit, charge in tariff.fixed_charge_slabs:
        if load_kw <= upper_limit:
            return charge
    return tariff.fixed_charge_slabs[-1][1]


def bill_breakdown(
    units_kwh: float, load_kw: float, tariff: TariffConfig = DEFAULT_TARIFF
) -> BillBreakdown:
    """Full monthly bill: energy + FPPPA + duty + fixed charge (GERC F8-F11)."""
    energy = energy_charge_inr(units_kwh, tariff)
    fpppa = tariff.fpppa_inr_per_kwh * units_kwh + tariff.fpppa_pct * energy
    duty = tariff.duty_rate * (energy + fpppa)
    fixed = fixed_charge_inr(load_kw, tariff)
    return BillBreakdown(
        units_kwh=units_kwh,
        energy_inr=energy,
        fpppa_inr=fpppa,
        duty_inr=duty,
        fixed_inr=fixed,
        total_inr=energy + fpppa + duty + fixed,
    )


def marginal_rate_inr(units_kwh: float, tariff: TariffConfig = DEFAULT_TARIFF) -> float:
    """Value of the *next* self-consumed kWh at this consumption level.

    ``(slab_rate x (1 + fpppa_pct) + fpppa_per_kwh) x (1 + duty_rate)``.
    This is the rate that solar savings should be valued at, not the average
    bill rate (research/CONSOLIDATED-RESEARCH-PLAN.md section 5).
    """
    if units_kwh < 0:
        raise ValueError("units_kwh must be >= 0")
    rate = tariff.energy_slabs[-1][1]
    for upper_limit, slab_rate in tariff.energy_slabs:
        if units_kwh < upper_limit:
            rate = slab_rate
            break
    return (rate * (1.0 + tariff.fpppa_pct) + tariff.fpppa_inr_per_kwh) * (
        1.0 + tariff.duty_rate
    )


def escalate_tariff(tariff: TariffConfig, factor: float) -> TariffConfig:
    """Scale energy, fixed and FPPPA rates by ``factor`` (duty % unchanged)."""
    if factor <= 0:
        raise ValueError("factor must be > 0")
    return TariffConfig(
        energy_slabs=tuple((limit, rate * factor) for limit, rate in tariff.energy_slabs),
        fixed_charge_slabs=tuple(
            (limit, charge * factor) for limit, charge in tariff.fixed_charge_slabs
        ),
        fpppa_inr_per_kwh=tariff.fpppa_inr_per_kwh * factor,
        fpppa_pct=tariff.fpppa_pct,
        duty_rate=tariff.duty_rate,
    )


__all__ = [
    "BillBreakdown",
    "DEFAULT_TARIFF",
    "TariffConfig",
    "bill_breakdown",
    "energy_charge_inr",
    "escalate_tariff",
    "fixed_charge_inr",
    "marginal_rate_inr",
]
