"""Financial engine: subsidies, monthly net metering, payback, NPV, IRR, LCOE.

Formulas (see ``docs/FORMULAS.md``)
-----------------------------------
F12 Monthly net metering:
    ``self = min(gen, cons)``; ``surplus = max(gen - cons, 0)``
    ``bill_after = bill(max(cons - gen, 0))``
    ``export_income = surplus x export_rate``
    ``savings = bill_before - bill_after + export_income``
F13 Annual savings = sum of the twelve monthly savings.
F14 Payback (years, interpolated):
    ``n + (capex - cumulative_n) / cash_flow_(n+1)`` at the first year the
    cumulative cash flow reaches the net capex.
F15 NPV: ``-capex + sum(CF_y / (1 + r)^y)``.
F16 IRR: the rate ``r`` at which NPV = 0 (bisection).
F17 LCOE: discounted lifetime cost / discounted lifetime energy.
F18 PM Surya Ghar subsidy: Rs 30,000/kW for the first 2 kW, Rs 18,000 for the
    third kW, capped at Rs 78,000.

References
----------
- GERC FY2026-27 tariff and net-metering rules (``core/tariff.py``).
- PM Surya Ghar Muft Bijli Yojana CFA guidelines (MNRE): subsidy structure.
- Research consolidation: ``research/CONSOLIDATED-RESEARCH-PLAN.md``
  sections 5 and 11 (marginal slab pricing, Rs 2.25 surplus export,
  inverter replacement around year 12, tariff escalation 0-4 %).
- Degradation schedule from ``core.degradation`` (formulas F4-F6, backed by
  Rahman et al. 2023, Energies 16, 3706).
"""

from __future__ import annotations

from dataclasses import dataclass

from .degradation import TechnologyPreset, forecast_lifetime
from .irradiance import MONTHLY_PSH, monthly_energy_share
from .tariff import (
    DEFAULT_TARIFF,
    TariffConfig,
    bill_breakdown,
    escalate_tariff,
)

MONTHS: tuple[str, ...] = tuple(MONTHLY_PSH)


def central_subsidy_inr(kwp: float) -> float:
    """F18: PM Surya Ghar central subsidy for a residential system."""
    if kwp <= 0:
        return 0.0
    if kwp <= 2.0:
        return 30_000.0 * kwp
    if kwp <= 3.0:
        return 60_000.0 + 18_000.0 * (kwp - 2.0)
    return 78_000.0


def generation_schedule(
    kwp: float,
    psh: float,
    pr: float,
    preset: TechnologyPreset,
    annual_degradation: float | None = None,
    years: int = 25,
) -> tuple[float, ...]:
    """Year-by-year AC generation from the degradation engine (F4-F6)."""
    forecast = forecast_lifetime(kwp, psh, pr, preset, annual_degradation, years)
    return tuple(row.energy_kwh for row in forecast.curve)


@dataclass(frozen=True)
class MonthResult:
    """One billing month under net metering."""

    month: str
    consumption_kwh: float
    generation_kwh: float
    self_consumed_kwh: float
    surplus_kwh: float
    bill_before_inr: float
    bill_after_inr: float
    export_income_inr: float
    savings_inr: float


def net_metering_month(
    month: str,
    consumption_kwh: float,
    generation_kwh: float,
    load_kw: float,
    export_rate_inr: float = 2.25,
    tariff: TariffConfig = DEFAULT_TARIFF,
) -> MonthResult:
    """F12: one month of GERC billing-cycle net metering."""
    if consumption_kwh < 0 or generation_kwh < 0:
        raise ValueError("energy values must be >= 0")
    if export_rate_inr < 0:
        raise ValueError("export_rate_inr must be >= 0")

    bill_before = bill_breakdown(consumption_kwh, load_kw, tariff).total_inr
    net_import = max(consumption_kwh - generation_kwh, 0.0)
    surplus = max(generation_kwh - consumption_kwh, 0.0)
    bill_after = bill_breakdown(net_import, load_kw, tariff).total_inr
    export_income = surplus * export_rate_inr

    return MonthResult(
        month=month,
        consumption_kwh=consumption_kwh,
        generation_kwh=generation_kwh,
        self_consumed_kwh=min(consumption_kwh, generation_kwh),
        surplus_kwh=surplus,
        bill_before_inr=bill_before,
        bill_after_inr=bill_after,
        export_income_inr=export_income,
        savings_inr=bill_before - bill_after + export_income,
    )


def annual_month_results(
    generation_kwh: float,
    annual_consumption_kwh: float,
    load_kw: float,
    export_rate_inr: float = 2.25,
    tariff: TariffConfig = DEFAULT_TARIFF,
    monthly_consumption_kwh: tuple[float, ...] | None = None,
) -> tuple[MonthResult, ...]:
    """F13: twelve monthly results for one year.

    Generation is spread over the months by the NASA POWER seasonal shape
    (``core.irradiance.monthly_energy_share``). Consumption is spread evenly
    unless a twelve-value monthly profile is supplied.
    """
    if monthly_consumption_kwh is not None and len(monthly_consumption_kwh) != 12:
        raise ValueError("monthly_consumption_kwh must have 12 values")
    shares = monthly_energy_share()
    rows: list[MonthResult] = []
    for index, month in enumerate(MONTHS):
        consumption = (
            monthly_consumption_kwh[index]
            if monthly_consumption_kwh is not None
            else annual_consumption_kwh / 12.0
        )
        rows.append(
            net_metering_month(
                month=month,
                consumption_kwh=consumption,
                generation_kwh=generation_kwh * shares[month],
                load_kw=load_kw,
                export_rate_inr=export_rate_inr,
                tariff=tariff,
            )
        )
    return tuple(rows)


def annual_savings_inr(
    generation_kwh: float,
    annual_consumption_kwh: float,
    load_kw: float,
    export_rate_inr: float = 2.25,
    tariff: TariffConfig = DEFAULT_TARIFF,
    monthly_consumption_kwh: tuple[float, ...] | None = None,
) -> float:
    """F13: total bill savings plus export income for one year."""
    return sum(
        row.savings_inr
        for row in annual_month_results(
            generation_kwh,
            annual_consumption_kwh,
            load_kw,
            export_rate_inr,
            tariff,
            monthly_consumption_kwh,
        )
    )


def payback_years(net_capex_inr: float, cash_flows: tuple[float, ...]) -> float | None:
    """F14: interpolated simple payback in years, or ``None`` if it never pays."""
    if net_capex_inr <= 0:
        return 0.0
    cumulative = 0.0
    for index, cash_flow in enumerate(cash_flows, start=1):
        previous = cumulative
        cumulative += cash_flow
        if cumulative >= net_capex_inr and cash_flow > 0:
            return (index - 1) + (net_capex_inr - previous) / cash_flow
    return None


def npv_inr(discount_rate: float, cash_flows: tuple[float, ...]) -> float:
    """F15: net present value of a cash-flow series starting at year 0."""
    if discount_rate <= -1:
        raise ValueError("discount_rate must be > -1")
    return sum(cf / (1.0 + discount_rate) ** year for year, cf in enumerate(cash_flows))


def irr(cash_flows: tuple[float, ...]) -> float | None:
    """F16: internal rate of return by bisection, ``None`` if no sign change."""
    if not any(cf < 0 for cf in cash_flows) or not any(cf > 0 for cf in cash_flows):
        return None
    low, high = -0.9999, 10.0
    f_low, f_high = npv_inr(low, cash_flows), npv_inr(high, cash_flows)
    if f_low * f_high > 0:
        return None
    for _ in range(200):
        mid = (low + high) / 2.0
        f_mid = npv_inr(mid, cash_flows)
        if abs(f_mid) < 1e-6:
            return mid
        if f_low * f_mid < 0:
            high, f_high = mid, f_mid
        else:
            low, f_low = mid, f_mid
    return (low + high) / 2.0


@dataclass(frozen=True)
class FinancialAssumptions:
    """Everything the financial model needs, with documented defaults."""

    system_kwp: float
    annual_consumption_kwh: float
    generation_kwh_by_year: tuple[float, ...]
    load_kw: float = 3.0
    cost_per_kwp_inr: float = 60_000.0
    subsidy_inr: float | None = None  # None -> PM Surya Ghar formula
    om_annual_inr: float = 4_000.0
    om_start_year: int = 6
    inverter_replacement_inr: float = 25_000.0
    inverter_replacement_year: int = 12
    export_rate_inr: float = 2.25
    tariff_escalation: float = 0.03
    discount_rate: float = 0.07
    tariff: TariffConfig = DEFAULT_TARIFF
    monthly_consumption_kwh: tuple[float, ...] | None = None

    def __post_init__(self) -> None:
        if self.system_kwp <= 0:
            raise ValueError("system_kwp must be > 0")
        if self.annual_consumption_kwh < 0:
            raise ValueError("annual_consumption_kwh must be >= 0")
        if len(self.generation_kwh_by_year) < 1:
            raise ValueError("generation_kwh_by_year must not be empty")
        if any(g < 0 for g in self.generation_kwh_by_year):
            raise ValueError("generation values must be >= 0")
        if self.load_kw <= 0:
            raise ValueError("load_kw must be > 0")
        if self.cost_per_kwp_inr < 0:
            raise ValueError("cost_per_kwp_inr must be >= 0")
        if self.subsidy_inr is not None and self.subsidy_inr < 0:
            raise ValueError("subsidy_inr must be >= 0")
        if self.om_annual_inr < 0 or self.inverter_replacement_inr < 0:
            raise ValueError("costs must be >= 0")
        if self.export_rate_inr < 0:
            raise ValueError("export_rate_inr must be >= 0")
        if self.tariff_escalation < 0:
            raise ValueError("tariff_escalation must be >= 0")
        if not 0 <= self.discount_rate < 1:
            raise ValueError("discount_rate must be in [0, 1)")
        if self.monthly_consumption_kwh is not None and len(self.monthly_consumption_kwh) != 12:
            raise ValueError("monthly_consumption_kwh must have 12 values")


@dataclass(frozen=True)
class YearRow:
    """One year of the financial projection."""

    year: int
    generation_kwh: float
    savings_inr: float
    om_inr: float
    inverter_inr: float
    cash_flow_inr: float
    cumulative_inr: float
    present_value_inr: float


@dataclass(frozen=True)
class FinancialResult:
    """Lifetime economics of one system."""

    net_capex_inr: float
    subsidy_inr: float
    rows: tuple[YearRow, ...]
    payback_years: float | None
    npv_inr: float
    irr: float | None
    lcoe_inr_per_kwh: float
    total_savings_inr: float
    final_cumulative_inr: float


def run_financial_model(assumptions: FinancialAssumptions) -> FinancialResult:
    """F12-F17: build the 25-year cash flow and its summary metrics."""
    subsidy = (
        central_subsidy_inr(assumptions.system_kwp)
        if assumptions.subsidy_inr is None
        else assumptions.subsidy_inr
    )
    net_capex = assumptions.system_kwp * assumptions.cost_per_kwp_inr - subsidy
    years = len(assumptions.generation_kwh_by_year)

    rows: list[YearRow] = []
    cumulative = 0.0
    for year, generation in enumerate(assumptions.generation_kwh_by_year, start=1):
        tariff = escalate_tariff(
            assumptions.tariff, (1.0 + assumptions.tariff_escalation) ** (year - 1)
        )
        savings = annual_savings_inr(
            generation_kwh=generation,
            annual_consumption_kwh=assumptions.annual_consumption_kwh,
            load_kw=assumptions.load_kw,
            export_rate_inr=assumptions.export_rate_inr,
            tariff=tariff,
            monthly_consumption_kwh=assumptions.monthly_consumption_kwh,
        )
        om = assumptions.om_annual_inr if year >= assumptions.om_start_year else 0.0
        inverter = (
            assumptions.inverter_replacement_inr
            if year == assumptions.inverter_replacement_year
            else 0.0
        )
        cash_flow = savings - om - inverter
        cumulative += cash_flow
        rows.append(
            YearRow(
                year=year,
                generation_kwh=generation,
                savings_inr=savings,
                om_inr=om,
                inverter_inr=inverter,
                cash_flow_inr=cash_flow,
                cumulative_inr=cumulative,
                present_value_inr=cash_flow / (1.0 + assumptions.discount_rate) ** year,
            )
        )

    cash_flows = (-net_capex,) + tuple(row.cash_flow_inr for row in rows)
    discounted_energy = sum(
        row.generation_kwh / (1.0 + assumptions.discount_rate) ** row.year
        for row in rows
    )
    discounted_cost = net_capex + sum(
        (row.om_inr + row.inverter_inr) / (1.0 + assumptions.discount_rate) ** row.year
        for row in rows
    )

    return FinancialResult(
        net_capex_inr=net_capex,
        subsidy_inr=subsidy,
        rows=tuple(rows),
        payback_years=payback_years(net_capex, tuple(row.cash_flow_inr for row in rows)),
        npv_inr=npv_inr(assumptions.discount_rate, cash_flows),
        irr=irr(cash_flows),
        lcoe_inr_per_kwh=(
            discounted_cost / discounted_energy if discounted_energy > 0 else float("inf")
        ),
        total_savings_inr=sum(row.savings_inr for row in rows),
        final_cumulative_inr=cumulative,
    )


__all__ = [
    "FinancialAssumptions",
    "FinancialResult",
    "MonthResult",
    "YearRow",
    "annual_month_results",
    "annual_savings_inr",
    "central_subsidy_inr",
    "generation_schedule",
    "irr",
    "net_metering_month",
    "npv_inr",
    "payback_years",
    "run_financial_model",
]
