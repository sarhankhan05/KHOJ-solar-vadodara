"""The load-shifting guide: planner results turned into recommendations.

``core/shift_planner.py`` answers *when* and *how much*. This module answers
*what should this household do*, in plain priorities:

1. **Do first**  - moves that are easy, lose no energy and are well covered by
   solar.
2. **Worth doing** - moves with a catch (a timer is needed, solar only covers
   part of the run, the appliance wastes some energy when moved).
3. **Good to know** - the billing-rule caveat, seasonal tips, appliances the
   household could add, battery hints.

Every recommendation carries a machine ``code`` and ``params`` (so screens can
translate it) and an English ``text`` (used by the Excel workbook and as a
fallback). Nothing here changes a number; it only reads the planner.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from .appliance_catalog import CATALOG, get_flex
from .day_model import MONTHS
from .shift_planner import (
    ApplianceChoice,
    PlanInput,
    catalog_json,
    clock,
    run_plan,
    willingness_sweep,
)

#: A move needs to cover at least this share of the run with solar to be "well covered".
GOOD_COVERAGE = 65.0
WEAK_COVERAGE = 40.0
#: Smaller moves than this (kWh a day) are not worth the routine change.
MIN_MOVED_KWH_DAY = 0.10

SOURCES: tuple[dict[str, str], ...] = (
    {"title": "GERC tariff schedule FY2026-27, MGVCL/DGVCL/PGVCL/UGVCL (clause 1.4: 60 paise ToU discount, 11:00-17:00, smart meters)",
     "url": "https://gercin.org/wp-content/uploads/2026/03/Tariff-Schedule-of-DGVCL-MGVCL-PGVCL-UGVCL-w.e.f.-01.04.2026.pdf"},
    {"title": "GERC press note, tariff orders FY2026-27 (ToU window widened to 6 hours, postpaid smart meters included)",
     "url": "https://gercin.org/wp-content/uploads/2026/03/English-Press-Note-.pdf"},
    {"title": "GERC order, Pet. No. 1821 of 2019 (Rs 2.25/unit for rooftop surplus after billing-cycle set-off)",
     "url": "https://www.gercin.org/wp-content/uploads/2019/12/Final-Order-in-Pet.-No.-1821-of-20191.pdf"},
    {"title": "Gujarat distributed RE regulations: residential net metering sets off all exports against imports, surplus at Rs 2.25",
     "url": "https://www.energetica-india.net/news/gujarat-allows-up-to-4-mw-distributed-re-systems-under-new-rules"},
    {"title": "How Gujarat settles residential rooftop solar by billing cycle (explainer with bill examples)",
     "url": "https://www.heavengreenenergy.com/blog/solar-export-rate-gujarat"},
    {"title": "IEA: India's electricity demand grows at night (summer evening peak, air conditioning)",
     "url": "https://www.iea.org/commentaries/india-s-electricity-demand-grows-at-night-managing-rising-cooling-demand"},
    {"title": "Winter electricity use in Indian homes: 6:30-10:30 morning peak from geysers and cooking",
     "url": "https://www.proquest.com/docview/2829839760"},
    {"title": "CLASP / BEE, residential energy consumption and appliance ownership in India (2024 household survey)",
     "url": "https://www.clasp.ngo/research/all/residential-appliance-energy-consumption-survey-india/"},
    {"title": "IIIT Hyderabad thesis: appliance-level electricity use in 21 Hyderabad homes (geyser energy that can move into solar hours)",
     "url": "https://cdn.iiit.ac.in/cdn/web2py.iiit.ac.in/research_centres/publications/download/mastersthesis.pdf.9eeb5cb2657a12fb.4d5320546865736973312e706466.pdf"},
    {"title": "Effect of sampling rate on PV self-consumption in load-shifting simulations (Energies, 2020)",
     "url": "https://www.mdpi.com/1996-1073/13/20/5393"},
    {"title": "TU Delft: hassle as a barrier to residential load shifting (households with solar panels)",
     "url": "https://repository.tudelft.nl/file/File_b481a5ef-487f-47a9-9d9e-47949b8e9715"},
    {"title": "Washing machine electricity use per cycle in India (top-load 0.4-0.6 kWh, front-load 0.8-1.2 kWh)",
     "url": "https://www.nobroker.in/appliance-services/guides/samsung-washing-machine-power-consumption/"},
    {"title": "Dishwasher wattage and units per cycle in India",
     "url": "https://www.bajajfinserv.in/dishwasher-wattage-explained"},
)

ASSUMPTIONS: tuple[str, ...] = (
    "The day shapes are typical, not measured in your home. The rest-of-house demand follows how often the home is occupied and the season; the sun follows Vadodara's latitude, with clear and cloudy days mixed by month.",
    "Monthly energy comes from the same forecast as the rest of the app (system size, calibrated performance ratio, NASA POWER monthly sun), so this guide never disagrees with the sizing and money tabs.",
    "Under Gujarat residential net metering, imports and exports are set off over the billing cycle, not by the hour. Today's value of shifting is therefore almost zero; the net-billing value is shown so you can see what is at stake if the rule changes.",
    "Net-billing value = the bill with hourly imports billed at the MGVCL slab rates and exports credited at your export rate, before minus after shifting.",
    "ToU concession: 60 paise per unit on grid imports between 11:00 and 17:00 for smart-meter homes. The tariff schedule does not say how MGVCL applies it to net-metered homes, so check with MGVCL before relying on it.",
    "Moving a geyser or pre-cooling an AC costs extra energy (15% and 25% by default) because heat or cold is lost while it waits. That energy is paid for in both billing rules.",
    "How much can move = how willing you are x how often the move is practical. Practicality depends on whether someone is home, whether a timer or delay-start is used, and whether a vehicle is parked at home.",
    "A single start time is chosen for the whole year (the one that gets the most solar over clear and cloudy days). Seasonal tweaks are shown separately.",
    "Appliance sizes and weekly uses are starting points. Change them to match your home.",
)


def _r(obj: Any, nd: int = 3) -> Any:
    """Round every float in a JSON-like structure."""
    if isinstance(obj, float):
        return round(obj, nd)
    if isinstance(obj, dict):
        return {k: _r(v, nd) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_r(v, nd) for v in obj]
    return obj


def _bill_change(value: float) -> str:
    """'saves about Rs 120 a year' / 'costs about Rs 86 a year' / 'does not change your bill'."""
    if abs(value) < 10:
        return "does not change your bill."
    return f"{'saves' if value > 0 else 'costs'} you about Rs {abs(value):,.0f} a year."


def _month_names(indices: list[int]) -> str:
    return ", ".join(MONTHS[i] for i in indices)


def _rec(code: str, priority: int, text: str, appliance: str | None = None, **params: Any) -> dict[str, Any]:
    return {"code": code, "priority": priority, "appliance": appliance, "params": _r(params), "text": text}


def _recommendations(
    inp: PlanInput,
    plan: dict[str, Any],
    timer_plan: dict[str, Any] | None,
    smart_plan: dict[str, Any] | None,
    suggestions: list[dict[str, Any]],
    sells_surplus: bool,
) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    s = plan["summary"]
    apps = plan["appliances"]

    if not apps:
        return [_rec("none_selected", 1, "Pick the appliances you have, then the guide will say when to run each one.")]

    # --- appliance by appliance -------------------------------------------------
    for a in apps:
        key, label = a["key"], a["label"]
        start, end = a["start_hour"], a["end_hour"]
        moved = a["moved_kwh_year"] / 365.0
        cov = a["coverage_pct"]
        if start is None or moved < MIN_MOVED_KWH_DAY or cov is None:
            recs.append(_rec(
                "skip", 3,
                f"{label}: not much to gain. With your answers only {moved:.2f} units a day can move.",
                key, moved_kwh_day=moved,
            ))
            continue
        b, today = a["value_net_billing_inr"], a["value_net_metering_inr"]
        window = f"{clock(start)} to {clock(end)}"
        params = dict(start=start, end=end, coverage=cov, moved_kwh_day=moved, value_billing=b,
                      value_today=today, uses_per_week=a["uses_per_week"], extra_kwh_year=a["extra_kwh_year"],
                      stretch=a["stretch"], run_power_kw=a["run_power_kw"], availability=a["availability"])
        wasteful = a["loss_factor"] > 0
        if wasteful and today < 0:
            recs.append(_rec(
                "run_if_billing_changes", 2,
                f"{label}: {window} is the best time, but moving it wastes about {a['extra_kwh_year']:.0f} units a year "
                f"(heat or cold lost while it waits). It costs you about Rs {abs(today):,.0f} a year under today's net metering and would "
                f"save about Rs {b:,.0f} a year if billing moves to net billing. Keep your usual time for now.",
                key, **params,
            ))
        elif cov >= GOOD_COVERAGE:
            recs.append(_rec(
                "run_at", 1,
                f"{label}: run it from {window}. Solar covers about {cov:.0f}% of the run, and about {moved:.1f} units a day move off the grid.",
                key, **params,
            ))
        elif cov >= WEAK_COVERAGE:
            recs.append(_rec(
                "run_at_partial", 2,
                f"{label}: {window} is the best time, but solar covers only about {cov:.0f}% of the run "
                f"(your panels are busy with the rest of the house, or clouds). Do it on sunny days.",
                key, **params,
            ))
        else:
            recs.append(_rec(
                "weak_cover", 2,
                f"{label}: even at the best time solar covers only about {cov:.0f}% of the run. "
                f"A larger system, a smaller load or a lower charging power would help.",
                key, **params,
            ))
        if a["stretch"] > 1.0:
            recs.append(_rec(
                "ev_stretch", 2,
                f"{label}: set the charger to about {a['run_power_kw']:.1f} kW instead of full power. "
                f"A slower charge follows the sun, and lifts solar cover from the full-power case.",
                key, run_power_kw=a["run_power_kw"], hours=a["duration_hours"],
            ))
        if a["availability"] < 0.4 and cov >= WEAK_COVERAGE:
            recs.append(_rec(
                "low_availability", 3,
                f"{label}: with your routine only about {a['availability'] * 100:.0f}% of days allow the move"
                + (", because the vehicle is rarely home in the daytime." if a["needs"] == "vehicle" else "."),
                key, availability=a["availability"], needs=a["needs"],
            ))
        # seasonal tweak: months where a different start would be clearly better
        tweaks = [
            m for m in range(12)
            if a["tuned_start_by_month"][m] is not None and a["coverage_pct_by_month"][m] is not None
            and abs(a["tuned_start_by_month"][m] - start) >= 1.0
            and a["tuned_coverage_pct_by_month"][m] - a["coverage_pct_by_month"][m] >= 8.0
        ]
        if len(tweaks) >= 2:
            ts = sorted(a["tuned_start_by_month"][m] for m in tweaks)[len(tweaks) // 2]
            recs.append(_rec(
                "seasonal_tweak", 3,
                f"{label}: in {_month_names(tweaks)} a start near {clock(ts)} works better than {clock(start)}.",
                key, months=[MONTHS[m] for m in tweaks], start=ts,
            ))

    # --- household-level -------------------------------------------------------
    if timer_plan is not None:
        gain = (timer_plan["summary"]["moved_kwh_day"] - s["moved_kwh_day"])
        gain_b = timer_plan["summary"]["value_net_billing_inr"] - s["value_net_billing_inr"]
        if gain >= 0.15:
            recs.append(_rec(
                "unlock_timer", 2,
                f"Use a timer, delay-start or smart plug: loading before you leave and starting later would move about "
                f"{gain:.1f} more units a day into the sun (worth about Rs {max(gain_b, 0):,.0f} a year under net billing).",
                None, extra_kwh_day=gain, value_billing=max(gain_b, 0.0),
            ))
    if smart_plan is not None:
        gain_today = smart_plan["summary"]["value_net_metering_inr"] - s["value_net_metering_inr"]
        if gain_today >= 50:
            recs.append(_rec(
                "smart_meter", 2,
                f"A smart meter earns the 60 paise a unit ToU concession on imports between 11 AM and 5 PM. With this plan that is about "
                f"Rs {gain_today:,.0f} a year. Ask MGVCL how it applies to net-metered homes.",
                None, value_today=gain_today,
            ))
    for sug in suggestions[:2]:
        recs.append(_rec(
            "suggest_add", 3,
            f"{sug['label']}: if you have one, it fits the sun well (about {sug['coverage_pct']:.0f}% covered) and "
            f"would move about {sug['moved_kwh_day']:.1f} units a day. Add it to see the plan.",
            sug["key"], coverage=sug["coverage_pct"], moved_kwh_day=sug["moved_kwh_day"], value_billing=sug["value_net_billing_inr"],
        ))

    wet = [m for m in (6, 7)]  # Jul, Aug
    cov_wet = [a["coverage_pct_by_month"][m] for a in apps for m in wet if a["coverage_pct_by_month"][m] is not None]
    cov_dry = [a["coverage_pct_by_month"][m] for a in apps for m in (1, 2, 3) if a["coverage_pct_by_month"][m] is not None]
    if cov_wet and cov_dry and sum(cov_wet) / len(cov_wet) < 55 and sum(cov_dry) / len(cov_dry) - sum(cov_wet) / len(cov_wet) > 15:
        recs.append(_rec(
            "monsoon", 3,
            f"In July and August the sun is weak and unreliable. Solar covers about {sum(cov_wet) / len(cov_wet):.0f}% of these runs against "
            f"{sum(cov_dry) / len(cov_dry):.0f}% in the dry season. Run them on bright days and relax the plan in the rains.",
            None, wet_pct=sum(cov_wet) / len(cov_wet), dry_pct=sum(cov_dry) / len(cov_dry),
        ))
    if s["evening_import_after_kwh_day"] >= 1.0 and s["battery_hint_kwh"] >= 1.0:
        recs.append(_rec(
            "battery_hint", 3,
            f"After shifting you still draw about {s['evening_import_after_kwh_day']:.1f} units a day from the grid between 5 and 11 PM. "
            f"If you ever want to cover that, a battery of about {s['battery_hint_kwh']:.1f} usable units is the size to ask about. "
            f"It is not needed for the plan above.",
            None, evening_kwh=s["evening_import_after_kwh_day"], battery_kwh=s["battery_hint_kwh"],
        ))
    if sells_surplus and s["export_after_kwh_year"] > 0:
        recs.append(_rec(
            "sells_surplus", 3,
            f"You chose to sell extra units. About {s['export_after_kwh_year']:.0f} units a year still go to MGVCL at your export rate. "
            f"Under net billing every unit you use yourself instead of selling is worth the import rate minus that export rate.",
            None, export_kwh=s["export_after_kwh_year"],
        ))
    if s["flex_scaled"]:
        recs.append(_rec(
            "flex_scaled", 3,
            "The appliances you picked use more than three quarters of what your bill says the home uses, so the guide scaled them down. "
            "Check the weekly uses and sizes.",
            None,
        ))

    # --- the rule of the meter, always shown ------------------------------------
    recs.append(_rec(
        "policy", 3,
        f"What shifting is worth depends on how the meter settles. Today's Gujarat billing-cycle net metering nets units across the whole month, "
        f"so moving use to midday {_bill_change(s['value_net_metering_inr'])} "
        f"It does raise the solar you use yourself from {s['self_consumption_before_pct']:.0f}% to {s['self_consumption_after_pct']:.0f}%, "
        f"which would be worth about Rs {s['value_net_billing_inr']:,.0f} a year if billing moves to hourly net billing.",
        None, value_today=s["value_net_metering_inr"], value_billing=s["value_net_billing_inr"],
        sc_before=s["self_consumption_before_pct"], sc_after=s["self_consumption_after_pct"],
    ))
    recs.sort(key=lambda r: (r["priority"], -float(r["params"].get("value_billing", 0) or 0)))
    return recs


def _suggest_additions(inp: PlanInput) -> list[dict[str, Any]]:
    have = {c.key for c in inp.choices}
    out: list[dict[str, Any]] = []
    for spec in CATALOG:
        if spec.key in have:
            continue
        alone = run_plan(replace(inp, choices=(ApplianceChoice(spec.key),)))
        a = alone["appliances"][0]
        moved = a["moved_kwh_year"] / 365.0
        if a["coverage_pct"] is None or moved < 0.15 or a["coverage_pct"] < GOOD_COVERAGE:
            continue
        if a["loss_factor"] > 0:
            continue
        out.append({"key": spec.key, "label": spec.label, "coverage_pct": a["coverage_pct"], "moved_kwh_day": moved,
                    "value_net_billing_inr": a["value_net_billing_inr"]})
    out.sort(key=lambda x: x["value_net_billing_inr"], reverse=True)
    return out


def build_guide(inp: PlanInput, sells_surplus: bool = False, extras: bool = True) -> dict[str, Any]:
    """Everything the screens and the Excel workbook need, as JSON-ready data.

    ``extras=False`` skips the what-if runs (timer, smart meter, suggestions,
    willingness sweep); the tests use it to check the core on its own.
    """
    plan = run_plan(inp)
    timer_plan = smart_plan = None
    suggestions: list[dict[str, Any]] = []
    sweep: list[dict[str, Any]] = []
    if extras and inp.choices:
        if not inp.automation:
            timer_plan = run_plan(replace(inp, automation=True))
        if not inp.smart_meter:
            smart_plan = run_plan(replace(inp, smart_meter=True))
        suggestions = _suggest_additions(inp)
        sweep = willingness_sweep(inp)
    recs = _recommendations(inp, plan, timer_plan, smart_plan, suggestions, sells_surplus)
    out = {
        "inputs": {
            "monthly_kwh": inp.monthly_kwh,
            "annual_generation_kwh": inp.annual_generation_kwh,
            "willingness": inp.willingness,
            "presence": inp.presence,
            "automation": inp.automation,
            "smart_meter": inp.smart_meter,
            "export_rate_inr": inp.export_rate_inr,
            "appliances": [
                {"key": c.key, "size": c.size or get_flex(c.key).default_variant,
                 "uses_per_week": c.uses_per_week if c.uses_per_week is not None else get_flex(c.key).default_uses_per_week}
                for c in inp.choices
            ],
        },
        **plan,
        "recommendations": recs,
        "suggestions": suggestions,
        "sensitivity": sweep,
        "assumptions": list(ASSUMPTIONS),
        "sources": list(SOURCES),
        "catalog": catalog_json(),
    }
    return _r(out, 3)


__all__ = ["ASSUMPTIONS", "SOURCES", "build_guide"]
