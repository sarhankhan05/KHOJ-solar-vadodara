"""System design recommendations beyond the raw kWp number.

Turns the sized capacity into concrete, explainable choices:

- **Panel count** for common module wattages: ``N = ceil(S x 1000 / W)``
  (F30), plus the actual DC capacity and roof area used.
- **Inverter AC size**: ``P_ac ~= P_dc / 1.25``, rounded up to a standard
  size (F31). DC/AC ratios of 1.1-1.3 are normal for Indian rooftops.
- **Best-value offset**: sweep the target offset and evaluate the full
  25-year NPV for each (F32). Oversizing past the subsidy cap can reduce
  NPV even though it produces more energy.
- **Practical advice**: conditional, human-readable next steps (F33).

References
----------
- Project brief formulas F2-F6 (sizing, yield).
- GERC tariff and PM Surya Ghar subsidy: ``core/tariff.py``, ``core/finance.py``.
- Vadodara soiling: ~0.37 %/day dry season (IIT Gandhinagar study, see
  ``research/domain-researcher``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .degradation import TechnologyPreset
from .finance import FinancialAssumptions, generation_schedule, run_financial_model
from .sizing import MAX_SURPLUS_OFFSET, SizingInput, size_system

#: Common residential module sizes sold in India (2026).
STANDARD_MODULE_WP: tuple[float, ...] = (540.0, 550.0, 580.0, 590.0)

#: Common residential inverter AC sizes (kW).
STANDARD_INVERTER_KW: tuple[float, ...] = (
    1.5, 2.0, 2.5, 3.0, 3.3, 4.0, 5.0, 6.0, 8.0, 10.0,
)

#: Normal DC/AC ratio for a fixed-tilt Indian rooftop.
DEFAULT_DC_AC_RATIO = 1.25


@dataclass(frozen=True)
class ModuleOption:
    """One panel wattage turned into a countable array."""

    wattage_wp: float
    panel_count: int
    dc_kwp: float
    required_kwp: float
    roof_area_m2: float
    fits_roof: bool

    @property
    def overshoot_kwp(self) -> float:
        """Extra capacity caused by rounding up to whole panels."""
        return self.dc_kwp - self.required_kwp


def module_options(
    required_kwp: float,
    area_per_kwp_m2: float,
    roof_area_m2: float,
    wattages: tuple[float, ...] = STANDARD_MODULE_WP,
) -> tuple[ModuleOption, ...]:
    """F30: panel count and roof use for each standard module wattage."""
    if required_kwp <= 0:
        raise ValueError("required_kwp must be > 0")
    if area_per_kwp_m2 <= 0:
        raise ValueError("area_per_kwp_m2 must be > 0")
    if roof_area_m2 <= 0:
        raise ValueError("roof_area_m2 must be > 0")

    options: list[ModuleOption] = []
    for wattage in wattages:
        if wattage <= 0:
            raise ValueError("module wattages must be > 0")
        count = math.ceil(required_kwp * 1000.0 / wattage)
        dc_kwp = count * wattage / 1000.0
        roof_area = dc_kwp * area_per_kwp_m2
        options.append(
            ModuleOption(
                wattage_wp=wattage,
                panel_count=count,
                dc_kwp=dc_kwp,
                required_kwp=required_kwp,
                roof_area_m2=roof_area,
                fits_roof=roof_area <= roof_area_m2 + 1e-9,
            )
        )
    return tuple(options)


def recommended_module(
    options: tuple[ModuleOption, ...],
) -> ModuleOption | None:
    """Fewest panels among the options that fit the roof (then smallest DC)."""
    fitting = [option for option in options if option.fits_roof]
    pool = fitting or list(options)
    if not pool:
        return None
    return min(pool, key=lambda option: (option.panel_count, option.dc_kwp))


@dataclass(frozen=True)
class InverterOption:
    """Recommended inverter and the resulting DC/AC ratio."""

    ac_kw: float
    dc_ac_ratio: float


def recommend_inverter(
    dc_kwp: float, dc_ac_ratio: float = DEFAULT_DC_AC_RATIO
) -> InverterOption:
    """F31: smallest standard inverter that keeps the DC/AC ratio reasonable."""
    if dc_kwp <= 0:
        raise ValueError("dc_kwp must be > 0")
    if not 1.0 <= dc_ac_ratio <= 1.6:
        raise ValueError("dc_ac_ratio must be in [1.0, 1.6]")

    target = dc_kwp / dc_ac_ratio
    for size in STANDARD_INVERTER_KW:
        if size >= target:
            return InverterOption(ac_kw=size, dc_ac_ratio=dc_kwp / size)
    largest = STANDARD_INVERTER_KW[-1]
    return InverterOption(ac_kw=largest, dc_ac_ratio=dc_kwp / largest)


@dataclass(frozen=True)
class OffsetScenarioInput:
    """Household + policy inputs held constant while the offset varies."""

    annual_consumption_kwh: float
    psh: float
    pr: float
    preset: TechnologyPreset
    roof_area_m2: float
    area_per_kwp_m2: float
    load_kw: float
    sanctioned_load_kw: float | None = None
    cost_per_kwp_inr: float = 60_000.0
    export_rate_inr: float = 2.25
    tariff_escalation: float = 0.03
    discount_rate: float = 0.07


@dataclass(frozen=True)
class OffsetScenario:
    """One point of the offset sweep."""

    offset: float
    system_kwp: float
    subsidy_inr: float
    net_capex_inr: float
    payback_years: float | None
    npv_inr: float


def optimise_offset(
    inputs: OffsetScenarioInput,
    min_offset: float = 0.50,
    max_offset: float = 1.00,
    step: float = 0.05,
    allow_surplus: bool = False,
) -> tuple[OffsetScenario, ...]:
    """F32: evaluate NPV for each target offset, in increasing offset order.

    With ``allow_surplus`` the sweep may go above 100 % (up to
    ``MAX_SURPLUS_OFFSET``) so the best-value size can include units sold to
    the utility. The default keeps the original 50-100 % behaviour.
    """
    ceiling = MAX_SURPLUS_OFFSET if allow_surplus else 1.0
    if not 0 < min_offset <= max_offset <= ceiling:
        raise ValueError(f"require 0 < min_offset <= max_offset <= {ceiling:g}")
    if step <= 0:
        raise ValueError("step must be > 0")

    scenarios: list[OffsetScenario] = []
    offset = min_offset
    while offset <= max_offset + 1e-9:
        sizing = size_system(
            SizingInput(
                annual_consumption_kwh=inputs.annual_consumption_kwh,
                target_offset=offset,
                psh=inputs.psh,
                pr=inputs.pr,
                usable_roof_area_m2=inputs.roof_area_m2,
                area_per_kwp_m2=inputs.area_per_kwp_m2,
                sanctioned_load_kw=inputs.sanctioned_load_kw,
                allow_surplus=allow_surplus,
            )
        )
        schedule = generation_schedule(
            sizing.final_kwp, inputs.psh, inputs.pr, inputs.preset
        )
        economics = run_financial_model(
            FinancialAssumptions(
                system_kwp=sizing.final_kwp,
                annual_consumption_kwh=inputs.annual_consumption_kwh,
                generation_kwh_by_year=schedule,
                load_kw=inputs.load_kw,
                cost_per_kwp_inr=inputs.cost_per_kwp_inr,
                export_rate_inr=inputs.export_rate_inr,
                tariff_escalation=inputs.tariff_escalation,
                discount_rate=inputs.discount_rate,
            )
        )
        scenarios.append(
            OffsetScenario(
                offset=round(offset, 4),
                system_kwp=sizing.final_kwp,
                subsidy_inr=economics.subsidy_inr,
                net_capex_inr=economics.net_capex_inr,
                payback_years=economics.payback_years,
                npv_inr=economics.npv_inr,
            )
        )
        offset = round(offset + step, 10)
    return tuple(scenarios)


def best_offset_by_npv(
    scenarios: tuple[OffsetScenario, ...],
) -> OffsetScenario | None:
    """Offset with the highest 25-year NPV (the best-value size)."""
    return max(scenarios, key=lambda scenario: scenario.npv_inr, default=None)


@dataclass(frozen=True)
class AdviceItem:
    """One practical next step for the household."""

    category: str  # "design" | "money" | "maintenance" | "process"
    title: str
    detail: str
    priority: str  # "high" | "medium" | "info"


def build_advice(
    *,
    shading_level: str = "none",
    offset: float = 0.85,
    system_kwp: float = 0.0,
    payback_years: float | None = None,
    monthly_surplus_kwh: float = 0.0,
    roof_limited: bool = False,
    above_sanctioned_load: bool = False,
    bifacial: bool = False,
    roof_albedo: float = 0.0,
    sell_surplus: bool = False,
    export_income_inr: float = 0.0,
) -> tuple[AdviceItem, ...]:
    """F33: conditional, prioritised recommendations derived from the result."""
    items: list[AdviceItem] = []

    if shading_level in {"low", "moderate", "high"}:
        items.append(
            AdviceItem(
                "design",
                "Get a shade survey before finalising the layout",
                f"You reported {shading_level} shading. Ask for a shadow analysis at "
                "9am, noon and 3pm; micro-inverters or optimisers can rescue partly "
                "shaded arrays.",
                "high",
            )
        )
    if roof_limited:
        items.append(
            AdviceItem(
                "design",
                "Your roof is the limit, not your bill",
                "Use the highest-Wp modules you can afford, clear more shadow-free "
                "area, or accept a lower offset. Do not let an installer cram a "
                "shaded array onto the roof.",
                "high",
            )
        )
    if above_sanctioned_load:
        items.append(
            AdviceItem(
                "process",
                "Apply for a sanctioned-load increase",
                "MGVCL may block or delay the connection if the array is above your "
                "sanctioned load. Start that application early.",
                "high",
            )
        )
    if sell_surplus:
        # Positive-offset mode: extra units are the point, so the "oversizing"
        # and "80-90%" warnings are replaced by revenue-specific advice.
        items.append(
            AdviceItem(
                "money",
                "Selling extra units earns little per unit",
                f"About {monthly_surplus_kwh:,.0f} kWh/month is sold to MGVCL for "
                f"roughly Rs {export_income_inr:,.0f}/year. That is far below what "
                "you save on every unit you use yourself, so the extra panels "
                "pay back slowly. Check the best-value chart.",
                "medium",
            )
        )
        items.append(
            AdviceItem(
                "process",
                "Confirm surplus-sale terms with MGVCL first",
                "Ask for the written net-metering agreement: the rate for exported "
                "units, how the year-end surplus is settled, and whether your "
                "sanctioned load allows the bigger array.",
                "high",
            )
        )
    elif monthly_surplus_kwh > 0:
        items.append(
            AdviceItem(
                "money",
                "You may be oversizing",
                f"About {monthly_surplus_kwh:,.0f} kWh/month is exported at only "
                "Rs 2.25/unit. Check the best-value offset chart before paying for "
                "extra capacity.",
                "medium",
            )
        )
    if offset > 0.90 and not sell_surplus:
        items.append(
            AdviceItem(
                "money",
                "80-90% offset usually gives the best return",
                "Above that, most extra units become cheap surplus instead of "
                "avoided slab-rate units.",
                "medium",
            )
        )
    if bifacial and roof_albedo < 0.40:
        items.append(
            AdviceItem(
                "design",
                "Bifacial may not pay on a dark roof",
                f"Your roof albedo is about {roof_albedo:.2f}. Without a bright, "
                "open mounting height, the rear-side gain is small - compare a "
                "monofacial TOPCon price.",
                "medium",
            )
        )
    if payback_years is not None and payback_years > 6:
        items.append(
            AdviceItem(
                "money",
                "Payback is long - shop around",
                f"About {payback_years:.1f} years. Get at least three quotes, check "
                "the subsidy paperwork, and compare a smaller system.",
                "medium",
            )
        )

    items.extend(
        [
            AdviceItem(
                "maintenance",
                "Clean more often November-May",
                "Vadodara dust costs ~0.37%/day of output in the dry season. Every "
                "1-2 weeks is ideal then; the monsoon does most of the cleaning.",
                "high",
            ),
            AdviceItem(
                "process",
                "Apply for the subsidy and net metering before installation",
                "Use the PM Surya Ghar portal and a registered vendor with ALMM/DCR "
                "modules. Keep the approval, meter and commissioning papers.",
                "high",
            ),
            AdviceItem(
                "process",
                "Keep your nameplate and warranty documents",
                "Photograph the panel and inverter nameplates at handover. Claims "
                "need model and serial numbers.",
                "info",
            ),
            AdviceItem(
                "process",
                "No backup during outages without a battery",
                "A grid-tied inverter shuts down when the grid fails (anti-islanding). "
                "Plan a battery separately if you need backup.",
                "info",
            ),
        ]
    )
    return tuple(items)


__all__ = [
    "AdviceItem",
    "DEFAULT_DC_AC_RATIO",
    "InverterOption",
    "ModuleOption",
    "OffsetScenario",
    "OffsetScenarioInput",
    "STANDARD_INVERTER_KW",
    "STANDARD_MODULE_WP",
    "best_offset_by_npv",
    "build_advice",
    "module_options",
    "optimise_offset",
    "recommend_inverter",
    "recommended_module",
]
