"""Sizing engine: how many kWp does this household actually need?

Formulas (see ``docs/FORMULAS.md``)
-----------------------------------
F1  Specific yield:   ``Y = PSH x 365 x PR``                 [kWh/kWp/yr]
F2  Demand size:      ``S_demand = E_annual x f / (365 x PSH x PR)``
F3  Roof size:        ``S_roof = A_shadow_free / a_kWp``

References
----------
- Project brief, "Core Mathematical Architecture for Tool" slide:
  ``S_demand(kWp) = Annual kWh x Target Offset (%) / (365 x PSH x PR)``
  and ``S_roof(kWp) = Shadow-Free Roof Area / Area per kWp``.
- NASA POWER 2001-2025 GHI for Vadodara (``core/irradiance.py``).
- Performance ratio 0.76 from the 20-site survey calibration plan
  (``research/project-researcher/RESEARCH.md`` section 4.3) and the domain
  research range 0.70-0.82 (``research/CONSOLIDATED-RESEARCH-PLAN.md``).
- Roof area per kWp 6.5-7.5 m2 (domain research, module dimensions plus tilt
  row spacing).
- Subsidy cap 3 kWp: PM Surya Ghar CFA (Rs 30,000/kW for the first 2 kW plus
  Rs 18,000 for the third kW, maximum Rs 78,000).
"""

from __future__ import annotations

from dataclasses import dataclass

from .irradiance import annual_average_psh
from .units import DAYS_PER_YEAR

#: PM Surya Ghar subsidy saturates at 3 kWp (zero marginal subsidy above it).
CENTRAL_SUBSIDY_CAP_KWP = 3.0

#: Highest target offset the "sell extra units to MGVCL" (positive offset) mode
#: will size for. Only reachable with ``allow_surplus=True``; the default
#: behaviour stays capped at 100 %.
MAX_SURPLUS_OFFSET = 1.5


def specific_yield_kwh_per_kwp(psh: float, pr: float) -> float:
    """F1: annual specific yield in kWh per kWp.

    ``Y = PSH x 365 x PR``

    With the defaults (5.41 PSH, 0.76 PR) this is ~1,500 kWh/kWp/yr, in the
    benchmark range 1,450-1,720 measured for Vadodara/Gujarat.
    """
    return psh * DAYS_PER_YEAR * pr


@dataclass(frozen=True)
class SizingInput:
    """Inputs collected from the bill, the roof audit and the site survey.

    Parameters are validated on construction.
    """

    annual_consumption_kwh: float
    target_offset: float = 0.85
    psh: float = 5.41
    pr: float = 0.76
    usable_roof_area_m2: float | None = None
    area_per_kwp_m2: float = 7.0
    sanctioned_load_kw: float | None = None
    #: Positive-offset mode: size above 100 % and sell the extra units.
    allow_surplus: bool = False

    def __post_init__(self) -> None:
        if self.annual_consumption_kwh <= 0:
            raise ValueError("annual_consumption_kwh must be > 0")
        max_offset = MAX_SURPLUS_OFFSET if self.allow_surplus else 1.0
        if not 0 < self.target_offset <= max_offset:
            raise ValueError(f"target_offset must be in (0, {max_offset:g}]")
        if self.psh <= 0:
            raise ValueError("psh must be > 0")
        if not 0 < self.pr <= 1:
            raise ValueError("pr must be in (0, 1]")
        if self.usable_roof_area_m2 is not None and self.usable_roof_area_m2 <= 0:
            raise ValueError("usable_roof_area_m2 must be > 0 when given")
        if self.area_per_kwp_m2 <= 0:
            raise ValueError("area_per_kwp_m2 must be > 0")
        if self.sanctioned_load_kw is not None and self.sanctioned_load_kw <= 0:
            raise ValueError("sanctioned_load_kw must be > 0 when given")


@dataclass(frozen=True)
class SizingResult:
    """Three transparent numbers plus the recommended size."""

    demand_kwp: float
    roof_kwp: float | None
    final_kwp: float
    limiting_factor: str  # "demand" | "roof"
    specific_yield_kwh_per_kwp: float
    expected_annual_generation_kwh: float
    flags: tuple[str, ...]


def size_system(inputs: SizingInput) -> SizingResult:
    """Apply F2 and F3 and return the recommended array size.

    ``S_final = min(S_demand, S_roof)`` when a roof area is known, otherwise
    ``S_demand``. Sanctioned load and the subsidy cap are reported as flags,
    never silently applied as caps (GERC residential net metering rules and
    the subsidy cliff both need to be visible to the user).
    """
    yield_kwh_per_kwp = specific_yield_kwh_per_kwp(inputs.psh, inputs.pr)

    # F2: demand-driven size.
    demand_kwp = (
        inputs.annual_consumption_kwh
        * inputs.target_offset
        / (DAYS_PER_YEAR * inputs.psh * inputs.pr)
    )

    # F3: roof-constrained size.
    roof_kwp = (
        inputs.usable_roof_area_m2 / inputs.area_per_kwp_m2
        if inputs.usable_roof_area_m2 is not None
        else None
    )

    if roof_kwp is not None and roof_kwp < demand_kwp:
        final_kwp = roof_kwp
        limiting_factor = "roof"
    else:
        final_kwp = demand_kwp
        limiting_factor = "demand"

    flags: list[str] = []
    if limiting_factor == "roof":
        flags.append("roof_limited")
    if final_kwp > CENTRAL_SUBSIDY_CAP_KWP:
        flags.append("above_subsidy_cap")
    if (
        inputs.sanctioned_load_kw is not None
        and final_kwp > inputs.sanctioned_load_kw
    ):
        flags.append("above_sanctioned_load")

    return SizingResult(
        demand_kwp=demand_kwp,
        roof_kwp=roof_kwp,
        final_kwp=final_kwp,
        limiting_factor=limiting_factor,
        specific_yield_kwh_per_kwp=yield_kwh_per_kwp,
        expected_annual_generation_kwh=final_kwp * yield_kwh_per_kwp,
        flags=tuple(flags),
    )


def default_psh() -> float:
    """Convenience wrapper around the NASA POWER Vadodara annual average."""
    return annual_average_psh()


def hours_of_full_load(final_kwp: float, annual_generation_kwh: float) -> float:
    """Equivalent full-load hours (sanity check: ~1,500 h/yr for Vadodara)."""
    if final_kwp <= 0:
        raise ValueError("final_kwp must be > 0")
    return annual_generation_kwh / final_kwp


__all__ = [
    "CENTRAL_SUBSIDY_CAP_KWP",
    "SizingInput",
    "SizingResult",
    "default_psh",
    "hours_of_full_load",
    "size_system",
    "specific_yield_kwh_per_kwp",
]
