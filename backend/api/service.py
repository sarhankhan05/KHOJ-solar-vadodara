"""Orchestration for the API.

This module is the HTTP counterpart of ``main()`` in ``app.py``. It calls the
same engine functions with the same arguments in the same order, then shapes
the results into plain dictionaries. Nothing here calculates physics, tariffs
or money; if a number is wrong, the fix belongs in ``core/``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from billing.bill_ocr import extract_bill_text
from billing.bill_parser import parse_mgvcl_bill_text
from billing.schemas import confidence_band
from core.degradation import TECHNOLOGY_PRESETS, get_preset, scenario_forecasts
from core.design import (
    OffsetScenarioInput,
    best_offset_by_npv,
    build_advice,
    module_options,
    optimise_offset,
    recommend_inverter,
    recommended_module,
)
from core.finance import (
    FinancialAssumptions,
    annual_month_results,
    generation_schedule,
    run_financial_model,
)
from core.irradiance import annual_average_psh
from core.irradiance import MONTH_DAYS, monthly_energy_share
from core.load_profile import ProfileInput as HourlyInput, build_profile
from core.load_shift import (
    APPLIANCES,
    ApplianceShift,
    LoadShiftInput,
    annual_export_kwh,
    estimate_load_shift,
)
from core.recommend import RecommendationInput, score_panels
from core.sizing import MAX_SURPLUS_OFFSET, SizingInput, size_system
from core.tariff import bill_breakdown, marginal_rate_inr
from report.pdf_builder import ReportData, build_report_pdf
from survey.calibration import calibrated_performance_ratio

from .schemas import CalcInput

#: Typical albedo ranges by roof material. Kept identical to ``ROOF_ALBEDO`` in
#: ``app.py`` (``tests/test_api.py`` fails if the two ever drift apart).
ROOF_ALBEDO: dict[str, tuple[float, float]] = {
    "Bare concrete": (0.20, 0.35),
    "Terracotta tiles": (0.25, 0.40),
    "China mosaic": (0.35, 0.55),
    "White cool roof": (0.65, 0.88),
    "Metal sheet": (0.20, 0.60),
    # Anything else (gravel, asphalt, painted slab, mixed): a middle-of-the-road
    # range, so the bifacial score is neither favoured nor penalised.
    "Others": (0.20, 0.50),
}

#: Plain-language names for the recommendation factors (same as ``app.py``).
FACTOR_LABELS: dict[str, str] = {
    "roof_fit": "roof space",
    "budget": "price",
    "shading": "shading",
    "albedo_mounting": "roof reflectivity",
    "temperature": "heat tolerance",
    "degradation": "long-term aging",
    "target_offset": "year-25 output",
}

SHADING_CHOICES: tuple[str, ...] = ("None", "Low", "Moderate", "High")


class InputError(ValueError):
    """The request is well-formed but not acceptable (shown to the user)."""


# --------------------------------------------------------------------------
# Defaults and option lists for the frontend
# --------------------------------------------------------------------------
def default_technology_key() -> str:
    return next(iter(TECHNOLOGY_PRESETS))


def meta() -> dict[str, Any]:
    """Everything the frontend needs to draw its inputs."""
    return {
        "technologies": [asdict(preset) for preset in TECHNOLOGY_PRESETS.values()],
        "default_technology": default_technology_key(),
        "roof_types": [
            {"label": label, "albedo_low": low, "albedo_high": high}
            for label, (low, high) in ROOF_ALBEDO.items()
        ],
        "appliances": [asdict(appliance) for appliance in APPLIANCES],
        "shading_levels": list(SHADING_CHOICES),
        "factor_labels": FACTOR_LABELS,
        "defaults": {
            "monthly_kwh": 379.25,
            "load_kw": 7.0,
            "roof_m2": 105.88,
            "roof_type": next(iter(ROOF_ALBEDO)),
            "offset_pct": 85,
            "technology": default_technology_key(),
            "psh": round(annual_average_psh(), 2),
            "pr": calibrated_performance_ratio(),
            "area_per_kwp": 7.0,
            "capex_per_kwp": 60_000,
            "export_rate": 2.25,
            "escalation_pct": 3.0,
            "discount_pct": 7.0,
            "shading": "None",
            "appliances": ["washing_machine", "dishwasher"],
            "shift_share": 0.5,
            "smart_meter": False,
        },
        "annual_average_psh": annual_average_psh(),
    }


# --------------------------------------------------------------------------
# The calculation (mirrors app.py main())
# --------------------------------------------------------------------------
@dataclass
class Computation:
    """All engine objects for one set of inputs (needed by JSON and PDF)."""

    inp: CalcInput
    psh: float
    pr: float
    offset: float
    annual_consumption: float
    sizing: Any
    preset: Any
    forecasts: dict
    schedule: tuple
    economics: Any
    module_choices: tuple
    best_module: Any
    inverter: Any
    offset_scenarios: tuple
    best_offset: Any
    albedo_mid: float
    panel_scores: tuple
    shift_result: Any
    advice: list


def compute(inp: CalcInput) -> Computation:
    if inp.roof_type not in ROOF_ALBEDO:
        raise InputError(f"Unknown roof surface: {inp.roof_type!r}")
    if inp.shading not in SHADING_CHOICES:
        raise InputError(f"Unknown shading level: {inp.shading!r}")
    tech_key = inp.technology or default_technology_key()
    if tech_key not in TECHNOLOGY_PRESETS:
        raise InputError(f"Unknown panel technology: {tech_key!r}")
    known_appliances = {appliance.key for appliance in APPLIANCES}
    unknown = [key for key in inp.appliances if key not in known_appliances]
    if unknown:
        raise InputError(f"Unknown appliance(s): {', '.join(unknown)}")

    psh = inp.psh if inp.psh is not None else round(annual_average_psh(), 2)
    pr = inp.pr if inp.pr is not None else calibrated_performance_ratio()

    offset = inp.offset_pct / 100.0
    monthly_kwh = inp.monthly_kwh
    load_kw = inp.load_kw
    annual_consumption = monthly_kwh * 12.0

    try:
        sizing = size_system(
            SizingInput(
                annual_consumption_kwh=annual_consumption,
                target_offset=offset,
                psh=psh,
                pr=pr,
                usable_roof_area_m2=inp.roof_m2,
                area_per_kwp_m2=inp.area_per_kwp,
                sanctioned_load_kw=load_kw,
                allow_surplus=inp.sell_surplus,
            )
        )
        preset = get_preset(tech_key)
        forecasts = scenario_forecasts(sizing.final_kwp, psh, pr, preset)
        base_forecast = forecasts["base"]
        schedule = generation_schedule(sizing.final_kwp, psh, pr, preset)
        economics = run_financial_model(
            FinancialAssumptions(
                system_kwp=sizing.final_kwp,
                annual_consumption_kwh=annual_consumption,
                generation_kwh_by_year=schedule,
                load_kw=load_kw,
                cost_per_kwp_inr=inp.capex_per_kwp,
                export_rate_inr=inp.export_rate,
                tariff_escalation=inp.escalation_pct / 100.0,
                discount_rate=inp.discount_pct / 100.0,
            )
        )

        module_choices = module_options(sizing.final_kwp, inp.area_per_kwp, inp.roof_m2)
        best_module = recommended_module(module_choices)
        inverter = recommend_inverter(sizing.final_kwp)
        offset_scenarios = optimise_offset(
            OffsetScenarioInput(
                annual_consumption_kwh=annual_consumption,
                psh=psh,
                pr=pr,
                preset=preset,
                roof_area_m2=inp.roof_m2,
                area_per_kwp_m2=inp.area_per_kwp,
                load_kw=load_kw,
                sanctioned_load_kw=load_kw,
                cost_per_kwp_inr=inp.capex_per_kwp,
                export_rate_inr=inp.export_rate,
                tariff_escalation=inp.escalation_pct / 100.0,
                discount_rate=inp.discount_pct / 100.0,
            ),
            # Revenue mode sweeps 50-150 %; the normal mode keeps 50-100 %.
            max_offset=MAX_SURPLUS_OFFSET if inp.sell_surplus else 1.0,
            allow_surplus=inp.sell_surplus,
        )
        best_offset = best_offset_by_npv(offset_scenarios)

        albedo_mid = sum(ROOF_ALBEDO[inp.roof_type]) / 2
        panel_scores = score_panels(
            RecommendationInput(
                required_kwp=sizing.final_kwp,
                roof_area_m2=inp.roof_m2,
                roof_albedo=albedo_mid,
                shading_level=inp.shading.lower(),
                target_offset=min(offset, 1.0),
            )
        )
        winner = panel_scores[0]

        by_key = {appliance.key: appliance for appliance in APPLIANCES}
        shifts = tuple(
            ApplianceShift(
                appliance_key=key,
                uses_per_day=by_key[key].typical_uses_per_day,
                shift_share=inp.shift_share,
            )
            for key in inp.appliances
        )
        shift_result = estimate_load_shift(
            LoadShiftInput(
                shifts=shifts,
                annual_generation_kwh=base_forecast.first_year_energy_kwh,
                annual_consumption_kwh=annual_consumption,
                marginal_rate_inr=marginal_rate_inr(monthly_kwh),
                export_rate_inr=inp.export_rate,
                baseline_annual_bill_inr=12 * bill_breakdown(monthly_kwh, load_kw).total_inr,
                tou_concession_inr_per_kwh=0.60 if inp.smart_meter else 0.0,
            )
        )

        monthly_surplus = (
            annual_export_kwh(base_forecast.first_year_energy_kwh, annual_consumption) / 12.0
        )
        year1_months = annual_month_results(
            generation_kwh=schedule[0],
            annual_consumption_kwh=annual_consumption,
            load_kw=load_kw,
            export_rate_inr=inp.export_rate,
        )
        advice = build_advice(
            shading_level=inp.shading.lower(),
            offset=offset,
            system_kwp=sizing.final_kwp,
            payback_years=economics.payback_years,
            monthly_surplus_kwh=monthly_surplus,
            roof_limited="roof_limited" in sizing.flags,
            above_sanctioned_load="above_sanctioned_load" in sizing.flags,
            bifacial=winner.option.bifacial,
            roof_albedo=albedo_mid,
            sell_surplus=inp.sell_surplus,
            export_income_inr=sum(m.export_income_inr for m in year1_months),
        )
    except ValueError as exc:  # engine validation -> a readable message
        raise InputError(str(exc)) from exc

    return Computation(
        inp=inp,
        psh=psh,
        pr=pr,
        offset=offset,
        annual_consumption=annual_consumption,
        sizing=sizing,
        preset=preset,
        forecasts=forecasts,
        schedule=schedule,
        economics=economics,
        module_choices=module_choices,
        best_module=best_module,
        inverter=inverter,
        offset_scenarios=offset_scenarios,
        best_offset=best_offset,
        albedo_mid=albedo_mid,
        panel_scores=panel_scores,
        shift_result=shift_result,
        advice=advice,
    )


def payload(c: Computation) -> dict[str, Any]:
    """Shape a :class:`Computation` as JSON-ready data."""
    sizing, preset, economics = c.sizing, c.preset, c.economics
    psh, pr = c.psh, c.pr
    years = list(range(1, 26))

    # Series that app.py derives for its charts, taken from engine output.
    start = (1 - preset.first_year_loss) * sizing.final_kwp * psh * 365 * pr
    end = preset.warranty_retention_at_25 * sizing.final_kwp * psh * 365 * pr
    warranty_floor = [start + (end - start) * (year - 1) / 24 for year in years]
    net_position = [-economics.net_capex_inr] + [
        row.cumulative_inr - economics.net_capex_inr for row in economics.rows
    ]
    net_25y_gain = economics.final_cumulative_inr - economics.net_capex_inr

    # Month-by-month year-1 bills, straight from the engine's net-metering model
    # (the same function ``run_financial_model`` uses for year 1).
    monthly = annual_month_results(
        generation_kwh=c.schedule[0],
        annual_consumption_kwh=c.annual_consumption,
        load_kw=c.inp.load_kw,
        export_rate_inr=c.inp.export_rate,
    )

    panel_scores = []
    for score in c.panel_scores:
        entry = asdict(score)
        entry["strongest_factor"] = max(score.factor_scores, key=score.factor_scores.get)
        panel_scores.append(entry)

    return {
        "inputs": {
            "monthly_kwh": c.inp.monthly_kwh,
            "load_kw": c.inp.load_kw,
            "annual_consumption_kwh": c.annual_consumption,
            "offset": c.offset,
            "sell_surplus": c.inp.sell_surplus,
            "psh": psh,
            "pr": pr,
            "area_per_kwp": c.inp.area_per_kwp,
            "export_rate": c.inp.export_rate,
            "capex_per_kwp": c.inp.capex_per_kwp,
            "escalation_pct": c.inp.escalation_pct,
            "discount_pct": c.inp.discount_pct,
            "annual_average_psh": annual_average_psh(),
        },
        "summary": {
            "recommended_kwp": sizing.final_kwp,
            "payback_years": economics.payback_years,
            "net_25y_gain_inr": net_25y_gain,
        },
        "sizing": asdict(sizing),
        "hardware": {
            "modules": [asdict(option) for option in c.module_choices],
            "recommended_module": asdict(c.best_module) if c.best_module else None,
            "inverter": asdict(c.inverter),
        },
        "forecast": {
            "years": years,
            "optimistic": [row.energy_kwh for row in c.forecasts["optimistic"].curve],
            "base": [row.energy_kwh for row in c.forecasts["base"].curve],
            "conservative": [row.energy_kwh for row in c.forecasts["conservative"].curve],
            "warranty_floor": warranty_floor,
            "first_year_energy_kwh": c.forecasts["base"].first_year_energy_kwh,
            "preset": asdict(preset),
        },
        "economics": {
            "net_capex_inr": economics.net_capex_inr,
            "subsidy_inr": economics.subsidy_inr,
            "payback_years": economics.payback_years,
            "npv_inr": economics.npv_inr,
            "irr": economics.irr,
            "lcoe_inr_per_kwh": economics.lcoe_inr_per_kwh,
            "total_savings_inr": economics.total_savings_inr,
            "final_cumulative_inr": economics.final_cumulative_inr,
            "net_25y_gain_inr": net_25y_gain,
            "cash_position": {"years": [0] + years, "values": net_position},
            "rows": [asdict(row) for row in economics.rows],
        },
        "monthly": {
            "rows": [asdict(month) for month in monthly],
            "avg_bill_before_inr": sum(m.bill_before_inr for m in monthly) / 12.0,
            "avg_bill_after_inr": sum(m.bill_after_inr for m in monthly) / 12.0,
        },
        "offset": {
            "scenarios": [asdict(s) for s in c.offset_scenarios],
            "best": asdict(c.best_offset) if c.best_offset else None,
        },
        "panels": {
            "scores": panel_scores,
            "winner_key": c.panel_scores[0].option.key,
            "shading": c.inp.shading,
        },
        # Revenue (positive-offset) view: what is sold to MGVCL in year 1.
        "revenue": {
            "enabled": c.inp.sell_surplus,
            "export_rate_inr": c.inp.export_rate,
            "export_kwh_year1": sum(m.surplus_kwh for m in monthly),
            "export_income_year1_inr": sum(m.export_income_inr for m in monthly),
            "share_of_savings": (
                sum(m.export_income_inr for m in monthly)
                / max(sum(m.savings_inr for m in monthly), 1e-9)
            ),
            "max_offset": MAX_SURPLUS_OFFSET if c.inp.sell_surplus else 1.0,
        },
        "load_shift": asdict(c.shift_result),
        "advice": [asdict(item) for item in c.advice],
    }


def report_pdf(c: Computation) -> bytes:
    """The same two-page PDF the Streamlit app offers."""
    data = ReportData(
        generated_on=date.today().isoformat(),
        monthly_consumption_kwh=c.inp.monthly_kwh,
        sanctioned_load_kw=c.inp.load_kw,
        roof_area_m2=c.inp.roof_m2,
        roof_type=c.inp.roof_type,
        target_offset=c.offset,
        technology_label=c.preset.label,
        psh=c.psh,
        pr=c.pr,
        sizing=c.sizing,
        forecasts=c.forecasts,
        preset=c.preset,
        economics=c.economics,
        export_rate_inr=c.inp.export_rate,
        tariff_escalation=c.inp.escalation_pct / 100.0,
        discount_rate=c.inp.discount_pct / 100.0,
        sell_surplus=c.inp.sell_surplus,
    )
    return build_report_pdf(data)


# --------------------------------------------------------------------------
# Bill scan (mirrors _bill_scan_panel in app.py)
# --------------------------------------------------------------------------
def scan_bill(
    data: bytes | None, filename: str | None, pasted_text: str | None
) -> dict[str, Any]:
    from billing.bill_reader import read_bill, read_text

    if data:
        result = read_bill(data, filename or "bill")
    elif pasted_text and pasted_text.strip():
        result = read_text(pasted_text)
    else:
        raise InputError("Upload a bill or paste its text.")

    parsed = result.parsed
    bill = parsed.bill
    return {
        "overall_confidence": parsed.overall_confidence,
        "confidence_band": confidence_band(parsed.overall_confidence),
        "fields": [
            {
                "field": ev.field,
                "label": ev.field.replace("_", " ").title(),
                "value": str(getattr(bill, ev.field)),
                "confidence": ev.confidence,
            }
            for ev in parsed.evidence.values()
        ],
        "issues": [asdict(issue) for issue in parsed.issues],
        "bill": {
            "units_consumed_kwh": bill.units_consumed_kwh,
            "sanctioned_load_kw": bill.sanctioned_load_kw,
            "billing_period_months": bill.billing_period_months,
            "billing_month": bill.billing_month,
        },
        "source": result.source,
        "reads": result.reads,
        "notes": result.notes,
    }


def bill_status() -> dict[str, Any]:
    """What bill reading can do on this machine (Tesseract, languages, PDF scans)."""
    from billing.bill_ocr import ocr_status

    return ocr_status()


def load_profile(inp: Any) -> dict[str, Any]:
    """Hour-by-hour load-shifting plan (additive: reads ``compute``, changes nothing).

    ``inp`` is an ``api.schemas.ProfileInput`` (a ``CalcInput`` plus ``month``).
    """
    c = compute(inp)
    generation_year1 = c.schedule[0]
    months = list(monthly_energy_share())
    month = getattr(inp, "month", 0)
    if month == 0:
        period, days = "Average day of the year", 365
        daily_generation = generation_year1 / days
    else:
        key = months[month - 1]
        period, days = f"Average day in {key}", MONTH_DAYS[key]
        daily_generation = generation_year1 * monthly_energy_share()[key] / days

    by_key = {appliance.key: appliance for appliance in APPLIANCES}
    shifts = tuple(
        ApplianceShift(
            appliance_key=key,
            uses_per_day=by_key[key].typical_uses_per_day,
            shift_share=inp.shift_share,
        )
        for key in inp.appliances
    )
    result = build_profile(
        HourlyInput(
            daily_consumption_kwh=inp.monthly_kwh * 12.0 / 365.0,
            daily_generation_kwh=daily_generation,
            shifts=shifts,
        )
    )
    shift = c.shift_result
    return {
        "period": period,
        "month": month,
        "daily_consumption_kwh": inp.monthly_kwh * 12.0 / 365.0,
        "daily_generation_kwh": daily_generation,
        "system_kwp": c.sizing.final_kwp,
        "rows": [asdict(r) for r in result.rows],
        "schedule": [asdict(a) for a in result.schedule],
        "summary": {
            "shiftable_kwh_per_day": result.shiftable_kwh_per_day,
            "placed_kwh_per_day": result.placed_kwh_per_day,
            "unplaced_kwh_per_day": result.unplaced_kwh_per_day,
            "self_consumption_before_pct": result.self_consumption_before_pct,
            "self_consumption_after_pct": result.self_consumption_after_pct,
            "solar_headroom_kwh": result.solar_headroom_kwh,
            "peak_hours": list(result.peak_hours),
        },
        # The rupee value is the existing F19-F24 model, shown here for context only.
        "money": {
            "annual_value_inr": shift.annual_value_inr,
            "bill_reduction_pct": shift.bill_reduction_pct,
        },
        "notes": list(result.notes),
    }


def load_profile_xlsx(inp: Any) -> bytes:
    from report.profile_xlsx import build_profile_xlsx

    return build_profile_xlsx(load_profile(inp))


# --------------------------------------------------------------------------
# Load-shifting guide (additive: reads compute(), changes nothing)
# --------------------------------------------------------------------------
def shift_catalog() -> dict[str, Any]:
    """Appliance sizes, defaults and the routine options for the guide's inputs."""
    from core.appliance_catalog import PRESENCE_CHANCE
    from core.shift_planner import catalog_json

    return {
        "appliances": catalog_json(),
        "presence": list(PRESENCE_CHANCE),
        "defaults": {"presence": "sometimes", "automation": False, "shift_share": 0.5},
    }


def shift_guide(inp: Any) -> dict[str, Any]:
    """Full load-shifting guide for one household (``inp`` is ``api.schemas.ShiftGuideInput``)."""
    from core.appliance_catalog import CATALOG
    from core.shift_guide import build_guide
    from core.shift_planner import ApplianceChoice, PlanInput

    known = {a.key for a in CATALOG}
    if inp.shift_items is None:
        choices_raw = [(k, None, None) for k in inp.appliances]
    else:
        choices_raw = [(i.key, i.size, i.uses_per_week) for i in inp.shift_items]
    unknown = [k for k, _, _ in choices_raw if k not in known]
    if unknown:
        raise InputError(f"Unknown appliance(s): {', '.join(unknown)}")

    # The sizing/finance engine only knows the short list used by the money model, so it
    # is given just those; everything else is handled by the guide.
    legacy = {appliance.key for appliance in APPLIANCES}
    c = compute(inp.model_copy(update={"appliances": [k for k, _, _ in choices_raw if k in legacy]}))
    try:
        plan_in = PlanInput(
            monthly_kwh=inp.monthly_kwh,
            annual_generation_kwh=c.schedule[0],
            choices=tuple(ApplianceChoice(k, size, uses) for k, size, uses in choices_raw),
            willingness=inp.shift_share,
            presence=inp.presence,
            automation=inp.automation,
            smart_meter=inp.smart_meter,
            export_rate_inr=inp.export_rate,
            load_kw=inp.load_kw,
            custom_shape=tuple(inp.custom_shape) if inp.custom_shape else None,
        )
        guide = build_guide(plan_in, sells_surplus=inp.sell_surplus)
    except (ValueError, KeyError) as exc:
        raise InputError(str(exc.args[0] if exc.args else exc)) from exc
    guide["system"] = {
        "kwp": c.sizing.final_kwp,
        "annual_generation_kwh": c.schedule[0],
        "offset_pct": inp.offset_pct,
        "sell_surplus": inp.sell_surplus,
    }
    # The older whole-year estimate (F19-F24), kept so the two can be compared.
    guide["simple_estimate_inr"] = c.shift_result.annual_value_inr
    return guide


def shift_guide_xlsx(inp: Any) -> bytes:
    from report.shift_xlsx import build_shift_xlsx

    return build_shift_xlsx(shift_guide(inp))
