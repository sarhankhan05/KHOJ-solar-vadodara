"""Streamlit UI for the Vadodara residential solar sizer.

Run from the project root:

    .venv\\Scripts\\streamlit run app.py

The UI is organised for a non-technical homeowner: plain-language inputs in
the sidebar, a three-answer summary at the top, then focused tabs for system
size, money, panel choice, load shifting and the report. All calculations
come from the pure-Python engine in ``core/``.
"""

from __future__ import annotations

from datetime import date

import streamlit as st

from billing.bill_ocr import OCRDependencyError, extract_bill_text
from billing.bill_parser import parse_mgvcl_bill_text
from billing.schemas import confidence_band
from core.degradation import (
    TECHNOLOGY_PRESETS,
    get_preset,
    scenario_forecasts,
)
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
    generation_schedule,
    run_financial_model,
)
from core.irradiance import annual_average_psh
from core.load_shift import (
    APPLIANCES,
    ApplianceShift,
    LoadShiftInput,
    annual_export_kwh,
    estimate_load_shift,
)
from core.recommend import RecommendationInput, score_panels
from core.sizing import SizingInput, size_system
from core.tariff import bill_breakdown, marginal_rate_inr
from report.pdf_builder import ReportData, build_report_pdf
from survey.calibration import calibrated_performance_ratio

TECH_LABELS: dict[str, str] = {
    preset.label: key for key, preset in TECHNOLOGY_PRESETS.items()
}

#: Typical albedo ranges by roof material (domain research). The midpoint is
#: used by the technology matrix; bifacial rear-side gain is not credited in
#: the sizing engine (default 0 %).
ROOF_ALBEDO: dict[str, tuple[float, float]] = {
    "Bare concrete": (0.20, 0.35),
    "Terracotta tiles": (0.25, 0.40),
    "China mosaic": (0.35, 0.55),
    "White cool roof": (0.65, 0.88),
    "Metal sheet": (0.20, 0.60),
    "Others": (0.20, 0.50),
}

FACTOR_LABELS: dict[str, str] = {
    "roof_fit": "roof space",
    "budget": "price",
    "shading": "shading",
    "albedo_mounting": "roof reflectivity",
    "temperature": "heat tolerance",
    "degradation": "long-term aging",
    "target_offset": "year-25 output",
}


def inr(value: float) -> str:
    """Format a rupee amount with thousands separators."""
    return f"Rs {value:,.0f}"


@st.cache_data(show_spinner=False)
def _extract_bill_text(data: bytes, filename: str) -> tuple[str, float | None]:
    """Cache extraction by file bytes so reruns do not re-OCR the same bill."""
    return extract_bill_text(data, filename)


def _apply_style() -> None:
    """Small, robust style layer on top of the Streamlit theme."""
    st.markdown(
        """
        <style>
        .block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1050px;}
        [data-testid="stMetric"] {
            background-color: #ECFEFF;
            border: 1px solid #CFFAFE;
            border-radius: 12px;
            padding: 0.85rem 1rem;
        }
        [data-testid="stMetricLabel"] {font-weight: 600;}
        [data-testid="stSidebar"] {background-color: #F8FEFF;}
        h1 {color: #164E63;}
        h2, h3 {color: #164E63;}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _bill_scan_panel() -> None:
    """Optional MGVCL bill scan with a mandatory confirmation gate."""
    with st.expander("Have an MGVCL bill? Scan it (optional)"):
        bill_file = st.file_uploader(
            "MGVCL bill (PDF or photo)", type=["pdf", "png", "jpg", "jpeg"]
        )
        bill_paste = st.text_area("... or paste bill text", height=90)
        parsed_bill = None
        if bill_file is not None or bill_paste.strip():
            try:
                if bill_file is not None:
                    text, ocr_confidence = _extract_bill_text(
                        bill_file.getvalue(), bill_file.name
                    )
                else:
                    text, ocr_confidence = bill_paste, None
                parsed_bill = parse_mgvcl_bill_text(text, ocr_confidence)
            except OCRDependencyError as exc:
                st.error(str(exc))
            except Exception as exc:  # noqa: BLE001 - surface any read error in the UI
                st.error(f"Could not read the bill: {exc}")

        if parsed_bill is not None:
            band = confidence_band(parsed_bill.overall_confidence)
            st.caption(f"Overall confidence {parsed_bill.overall_confidence:.0%} ({band})")
            st.table(
                [
                    {
                        "Field": ev.field.replace("_", " ").title(),
                        "Value": str(getattr(parsed_bill.bill, ev.field)),
                        "Conf.": f"{ev.confidence:.0%}",
                    }
                    for ev in parsed_bill.evidence.values()
                ]
            )
            for issue in parsed_bill.issues:
                label = f"{issue.field}: {issue.message}"
                if issue.severity == "error":
                    st.error(label)
                else:
                    st.warning(label)

            units_on_bill = st.number_input(
                "Units on this bill (kWh)",
                min_value=0.0,
                value=float(parsed_bill.bill.units_consumed_kwh or 0.0),
            )
            parsed_months = parsed_bill.bill.billing_period_months or 1
            period_options = [1, 2]
            months_covered = st.selectbox(
                "Billing period covered",
                period_options,
                index=(
                    period_options.index(parsed_months)
                    if parsed_months in period_options
                    else 0
                ),
                format_func=lambda n: f"{n} month(s)",
            )
            checked = st.checkbox("I checked these values against the bill")
            if st.button("Use bill values", disabled=not checked):
                if parsed_bill.bill.sanctioned_load_kw is None or units_on_bill <= 0:
                    st.error("Sanctioned load and positive units are required.")
                else:
                    st.session_state["confirmed_bill"] = {
                        "monthly_kwh": units_on_bill / months_covered,
                        "load_kw": parsed_bill.bill.sanctioned_load_kw,
                        "month": parsed_bill.bill.billing_month,
                    }
                    st.rerun()


def main() -> None:
    st.set_page_config(page_title="Vadodara Solar Sizer", layout="centered")
    _apply_style()

    st.title("Vadodara Solar Sizer")
    st.markdown(
        "Find the right rooftop solar size for your home, what it will cost, "
        "and when it pays back."
    )
    st.caption(
        "For residential MGVCL customers in Vadodara. Estimates only - "
        "every number is explained and can be adjusted."
    )

    intro = st.columns(3)
    intro[0].markdown("**1. Describe your home**\n\nEnter your monthly units, roof area and load.")
    intro[1].markdown("**2. Get your size**\n\nSee the exact kWp for your use - not a 3.3 kW default.")
    intro[2].markdown("**3. Check the money**\n\nPayback, 25-year savings and how long panels last.")

    # ---------------- Sidebar inputs ----------------
    with st.sidebar:
        st.header("Your home")
        st.caption("Start with your monthly bill. Every other field has a sensible default.")

        _bill_scan_panel()

        confirmed_bill = st.session_state.get("confirmed_bill")
        if confirmed_bill:
            st.success(
                f"Using confirmed bill: {confirmed_bill['monthly_kwh']:.0f} kWh/month, "
                f"{confirmed_bill['load_kw']:.1f} kW sanctioned load."
            )
            if st.button("Clear bill values"):
                del st.session_state["confirmed_bill"]
                st.rerun()

        default_monthly = (
            float(confirmed_bill["monthly_kwh"]) if confirmed_bill else 379.25
        )
        monthly_kwh = st.number_input(
            "Average monthly electricity use (kWh)",
            min_value=1.0,
            max_value=10_000.0,
            value=default_monthly,
            step=10.0,
            disabled=confirmed_bill is not None,
            help="This is the 'units' on your MGVCL bill. 1 unit = 1 kWh.",
        )
        default_load = float(confirmed_bill["load_kw"]) if confirmed_bill else 7.0
        load_kw = st.number_input(
            "Sanctioned load (kW)",
            min_value=0.5,
            max_value=25.0,
            value=default_load,
            step=0.5,
            disabled=confirmed_bill is not None,
            help="Printed on your bill. It sets fixed charges, not a hard limit on solar.",
        )
        roof_m2 = st.number_input(
            "Shadow-free roof area (m2)",
            min_value=1.0,
            max_value=2_000.0,
            value=105.88,
            step=1.0,
            help="The part of the roof that gets sun most of the day. 1 kWp needs about 7 m2.",
        )
        roof_type = st.selectbox(
            "Roof surface",
            list(ROOF_ALBEDO),
            help="Used only for the bifacial panel score - darker roofs reflect less light.",
        )
        offset_pct = st.slider(
            "How much of your yearly use should solar cover?",
            min_value=50,
            max_value=100,
            value=85,
            step=5,
            format="%d%%",
            help="100% can create surplus that is paid only Rs 2.25/unit. 80-90% is usually best value.",
        )
        tech_label = st.selectbox(
            "Panel technology",
            list(TECH_LABELS),
            help="Mono PERC is cheapest; TOPCon/HJT age slower; bifacial needs a bright, open roof.",
        )

        st.divider()
        with st.expander("Advanced settings (optional)"):
            psh = st.number_input(
                "Solar resource, PSH (kWh/m2/day)",
                min_value=3.0,
                max_value=8.0,
                value=round(annual_average_psh(), 2),
                step=0.05,
                help="Peak sun hours for Vadodara (NASA POWER). Leave it unless you have measured data.",
            )
            pr = st.number_input(
                "Performance ratio",
                min_value=0.50,
                max_value=0.95,
                value=calibrated_performance_ratio(),
                step=0.01,
                help="Share of sunlight that becomes usable electricity. Calibrated from your 23 field sites.",
            )
            st.caption("PR is calibrated from the Phase 1 survey.")
            area_per_kwp = st.number_input(
                "Roof area per kWp (m2)",
                min_value=5.0,
                max_value=12.0,
                value=7.0,
                step=0.5,
                help="Modern modules need 6.5-7.5 m2 per kWp including spacing.",
            )
            capex_per_kwp = st.number_input(
                "Installed cost (Rs/kWp)",
                min_value=20_000,
                max_value=150_000,
                value=60_000,
                step=1_000,
                help="Typical Vadodara quotes are Rs 50,000-75,000/kWp for homes.",
            )
            export_rate = st.number_input(
                "Surplus export rate (Rs/kWh)",
                min_value=0.0,
                max_value=10.0,
                value=2.25,
                step=0.25,
                help="What the DISCOM pays for extra units after monthly netting.",
            )
            escalation_pct = st.number_input(
                "Tariff increase (%/yr)",
                min_value=0.0,
                max_value=10.0,
                value=3.0,
                step=0.5,
            )
            discount_pct = st.number_input(
                "Discount rate (%)", min_value=0.0, max_value=20.0, value=7.0, step=0.5
            )

    # ---------------- Engine ----------------
    offset = offset_pct / 100.0
    effective_monthly_kwh = (
        float(confirmed_bill["monthly_kwh"]) if confirmed_bill else monthly_kwh
    )
    effective_load_kw = float(confirmed_bill["load_kw"]) if confirmed_bill else load_kw
    annual_consumption = effective_monthly_kwh * 12.0

    inputs = SizingInput(
        annual_consumption_kwh=annual_consumption,
        target_offset=offset,
        psh=psh,
        pr=pr,
        usable_roof_area_m2=roof_m2,
        area_per_kwp_m2=area_per_kwp,
        sanctioned_load_kw=effective_load_kw,
    )
    sizing = size_system(inputs)
    preset = get_preset(TECH_LABELS[tech_label])
    forecasts = scenario_forecasts(sizing.final_kwp, psh, pr, preset)
    base_forecast = forecasts["base"]
    schedule = generation_schedule(sizing.final_kwp, psh, pr, preset)
    economics = run_financial_model(
        FinancialAssumptions(
            system_kwp=sizing.final_kwp,
            annual_consumption_kwh=annual_consumption,
            generation_kwh_by_year=schedule,
            load_kw=effective_load_kw,
            cost_per_kwp_inr=capex_per_kwp,
            export_rate_inr=export_rate,
            tariff_escalation=escalation_pct / 100.0,
            discount_rate=discount_pct / 100.0,
        )
    )
    payback_text = (
        f"{economics.payback_years:.1f} yr"
        if economics.payback_years is not None
        else "never"
    )
    net_25y_gain = economics.final_cumulative_inr - economics.net_capex_inr

    module_choices = module_options(sizing.final_kwp, area_per_kwp, roof_m2)
    best_module = recommended_module(module_choices)
    inverter = recommend_inverter(sizing.final_kwp)
    offset_scenarios = optimise_offset(
        OffsetScenarioInput(
            annual_consumption_kwh=annual_consumption,
            psh=psh,
            pr=pr,
            preset=preset,
            roof_area_m2=roof_m2,
            area_per_kwp_m2=area_per_kwp,
            load_kw=effective_load_kw,
            sanctioned_load_kw=effective_load_kw,
            cost_per_kwp_inr=capex_per_kwp,
            export_rate_inr=export_rate,
            tariff_escalation=escalation_pct / 100.0,
            discount_rate=discount_pct / 100.0,
        )
    )
    best_offset = best_offset_by_npv(offset_scenarios)

    # ---------------- Three answers at a glance ----------------
    summary = st.columns(3)
    summary[0].metric("Recommended system", f"{sizing.final_kwp:.2f} kWp")
    summary[0].caption("Panel capacity that covers your target offset")
    summary[1].metric("Pays for itself in", payback_text)
    summary[1].caption("Savings equal your cost after subsidy")
    summary[2].metric("25-year net gain", inr(net_25y_gain))
    summary[2].caption("After O&M and one inverter replacement")

    st.divider()

    # ---------------- Tabs ----------------
    tab_size, tab_money, tab_panel, tab_shift, tab_report = st.tabs(
        ["1. System size", "2. Money & payback", "3. Panel choice", "4. Load shifting", "5. Report"]
    )

    # ======== Tab 1: system size ========
    with tab_size:
        st.subheader("What size do you need?")
        st.caption(
            "We compare what your bill needs with what your roof can hold. "
            "The smaller of the two is the recommendation."
        )
        roof_value = (
            f"{sizing.roof_kwp:.1f} kWp" if sizing.roof_kwp is not None else "not given"
        )
        st.table(
            [
                {
                    "Measure": "Your yearly electricity use",
                    "Value": f"{annual_consumption:,.0f} kWh",
                    "Plain meaning": "About 12 months of your bill",
                },
                {
                    "Measure": "Size to cover your target",
                    "Value": f"{sizing.demand_kwp:.1f} kWp",
                    "Plain meaning": f"To supply {offset:.0%} of your yearly use",
                },
                {
                    "Measure": "Your roof can hold",
                    "Value": roof_value,
                    "Plain meaning": f"At {area_per_kwp:.1f} m2 per kWp",
                },
                {
                    "Measure": "Recommended",
                    "Value": f"{sizing.final_kwp:.1f} kWp",
                    "Plain meaning": "Limited by your use, not your roof"
                    if sizing.limiting_factor == "demand"
                    else "Limited by your roof area",
                },
            ]
        )

        if "roof_limited" in sizing.flags:
            st.warning(
                "Your roof is the limit. The recommended size is smaller than your "
                "consumption needs - consider higher-efficiency panels or a larger "
                "shadow-free area."
            )
        if "above_sanctioned_load" in sizing.flags:
            st.warning(
                "This is above your sanctioned load. MGVCL may ask you to increase it "
                "before approving the connection."
            )
        if "above_subsidy_cap" in sizing.flags:
            st.info(
                "Above 3 kWp the PM Surya Ghar subsidy stops. Extra kW still pay back "
                "in about 4-5 years if your home uses the units, but much slower if "
                "they are exported at Rs 2.25."
            )

        st.subheader("Hardware to ask for")
        if best_module is not None:
            st.markdown(
                f"**{best_module.panel_count} panels of {best_module.wattage_wp:.0f} Wp** "
                f"= {best_module.dc_kwp:.2f} kWp, using about "
                f"{best_module.roof_area_m2:.1f} m2 of roof."
            )
        st.table(
            [
                {
                    "Panel size": f"{option.wattage_wp:.0f} Wp",
                    "Panels": option.panel_count,
                    "Actual size": f"{option.dc_kwp:.2f} kWp",
                    "Roof used": f"{option.roof_area_m2:.1f} m2",
                    "Fits your roof": "Yes" if option.fits_roof else "No",
                }
                for option in module_choices
            ]
        )
        hardware = st.columns(2)
        hardware[0].metric("Inverter size", f"{inverter.ac_kw:.1f} kW")
        hardware[0].caption(f"DC/AC ratio {inverter.dc_ac_ratio:.2f} (normal 1.1-1.3)")
        hardware[1].metric(
            "Panels", f"{best_module.panel_count}" if best_module else "n/a"
        )
        hardware[1].caption("Fewest panels that still fit your roof")
        st.caption(
            "Panel count = required kWp / panel Wp, rounded up. A higher-Wp panel "
            "means fewer panels and less roof space. Match the inverter phase "
            "(1-phase or 3-phase) to your MGVCL connection."
        )

        st.subheader("How much will it make each year?")
        st.caption(
            "Panels lose a little output every year. The band shows the optimistic, "
            "base and conservative cases; the dashed line is the warranty minimum."
        )
        years = list(range(1, 26))
        degradation_data: dict[str, list[float] | list[int]] = {"Year": years}
        for name in ("optimistic", "base", "conservative"):
            degradation_data[name.capitalize()] = [
                row.energy_kwh for row in forecasts[name].curve
            ]
        start = (1 - preset.first_year_loss) * sizing.final_kwp * psh * 365 * pr
        end = preset.warranty_retention_at_25 * sizing.final_kwp * psh * 365 * pr
        degradation_data["Warranty floor"] = [
            start + (end - start) * (year - 1) / 24 for year in years
        ]
        st.line_chart(
            degradation_data,
            x="Year",
            y=["Optimistic", "Base", "Conservative", "Warranty floor"],
        )

        st.subheader("How long will the panels work?")
        life = st.columns(3)
        life[0].markdown("**25 years - warranty**")
        life[0].caption(
            f"The maker guarantees at least {preset.warranty_retention_at_25:.0%} "
            "output in year 25."
        )
        life[1].markdown("**25-30+ years - expected**")
        life[1].caption(
            "Panels keep producing after the warranty, just a little less each year."
        )
        life[2].markdown("**10-15 years - inverter**")
        life[2].caption(
            "The inverter usually fails first. We include one replacement in year 12."
        )
        st.caption(
            f"Assumption: {preset.first_year_loss:.0%} loss in year one, then "
            f"{preset.annual_degradation:.2%}/yr (range 0.45-0.90%). Hot Indian roofs "
            "often run 0.6-0.9%/yr, which is why the conservative case exists."
        )

        with st.expander("What affects how long a panel actually lasts?"):
            st.table(
                [
                    {
                        "Factor": "Heat",
                        "Effect": "Ages cells and plastics faster",
                        "In Vadodara": "May tops ~41 C; panels run 25-35 C hotter",
                    },
                    {
                        "Factor": "Dust",
                        "Effect": "Blocks light; can create hot spots",
                        "In Vadodara": "~0.37%/day soiling in the dry season",
                    },
                    {
                        "Factor": "Monsoon humidity",
                        "Effect": "Corrosion and delamination",
                        "In Vadodara": "80%+ humidity in July-August",
                    },
                    {
                        "Factor": "Shading",
                        "Effect": "Hot spots and mismatch losses",
                        "In Vadodara": "Check trees and nearby buildings",
                    },
                    {
                        "Factor": "Panel quality",
                        "Effect": "LID/PID resistance differs",
                        "In Vadodara": "N-type (TOPCon/HJT) ages slower",
                    },
                    {
                        "Factor": "Installation",
                        "Effect": "Micro-cracks, poor ventilation",
                        "In Vadodara": "Choose a certified installer",
                    },
                    {
                        "Factor": "Inverter",
                        "Effect": "Electronics wear out first",
                        "In Vadodara": "Budget one replacement",
                    },
                    {
                        "Factor": "Maintenance",
                        "Effect": "Cleaning and inspections",
                        "In Vadodara": "Clean more often Nov-May",
                    },
                ]
            )
            st.caption(
                "These factors are why we show a range instead of one number. "
                "The warranty is a guarantee, not a prediction."
            )

    # ======== Tab 2: money ========
    with tab_money:
        st.subheader("What it costs and what it saves")
        money = st.columns(4)
        money[0].metric("You pay after subsidy", inr(economics.net_capex_inr))
        money[0].caption(f"Subsidy: {inr(economics.subsidy_inr)}")
        money[1].metric("Payback", payback_text)
        money[1].caption("Years to earn back the cost")
        money[2].metric("25-year NPV", inr(economics.npv_inr))
        money[2].caption(f"At {discount_pct:.0f}% discount rate")
        money[3].metric("25-year net gain", inr(net_25y_gain))
        money[3].caption("Undiscounted, after all costs")

        st.subheader("Your cash position over time")
        st.caption(
            "Below zero you are still recovering the cost; above zero you are ahead. "
            "It crosses zero at the payback year."
        )
        net_position = [-economics.net_capex_inr] + [
            row.cumulative_inr - economics.net_capex_inr for row in economics.rows
        ]
        st.line_chart(
            {"Year": [0] + years, "Net cash position (Rs)": net_position},
            x="Year",
            y="Net cash position (Rs)",
        )

        st.subheader("How much should you offset?")
        st.caption(
            "More panels is not always better money: this re-runs the whole 25-year "
            "model at each target offset, including the 3 kWp subsidy cap and surplus "
            "at Rs 2.25."
        )
        st.line_chart(
            {
                "Target offset (%)": [
                    scenario.offset * 100 for scenario in offset_scenarios
                ],
                "25-year NPV (Rs)": [
                    scenario.npv_inr for scenario in offset_scenarios
                ],
            },
            x="Target offset (%)",
            y="25-year NPV (Rs)",
        )
        if best_offset is not None:
            best_payback = (
                f"{best_offset.payback_years:.1f} years"
                if best_offset.payback_years is not None
                else "never"
            )
            st.success(
                f"Best value at about {best_offset.offset:.0%} offset: "
                f"{best_offset.system_kwp:.1f} kWp, NPV {inr(best_offset.npv_inr)}, "
                f"payback {best_payback}."
            )

        with st.expander("Advanced financial measures"):
            st.table(
                [
                    {"Measure": "IRR", "Value": f"{economics.irr:.1%}" if economics.irr is not None else "n/a",
                     "Plain meaning": "Yearly return on the money invested"},
                    {"Measure": "LCOE", "Value": f"Rs {economics.lcoe_inr_per_kwh:.2f}/kWh",
                     "Plain meaning": "Your average cost per solar unit over 25 years"},
                    {"Measure": "Total savings", "Value": inr(economics.total_savings_inr),
                     "Plain meaning": "Bill savings + export income before costs"},
                    {"Measure": "Net cost", "Value": inr(economics.net_capex_inr),
                     "Plain meaning": "Installed cost minus subsidy"},
                ]
            )

        with st.expander("Assumptions behind the money"):
            st.markdown(
                f"""
- **Tariff:** GERC FY2026-27 urban residential slabs (Rs 3.05 / 3.50 / 4.15 / 5.20)
  plus FPPPA and 15% duty. Fixed charges remain after solar.
- **Surplus export:** Rs {export_rate:.2f}/kWh (only for units above monthly use).
- **Subsidy:** PM Surya Ghar, capped at Rs 78,000 (3 kWp).
- **Cost:** Rs {capex_per_kwp:,.0f}/kWp installed; O&M Rs 4,000/yr from year 6;
  inverter Rs 25,000 in year 12.
- **Escalation / discount:** {escalation_pct:.0f}% tariff increase per year,
  {discount_pct:.0f}% discount rate.
- All formulas and sources: `docs/FORMULAS.md`.
                """
            )

    # ======== Tab 3: panel choice ========
    with tab_panel:
        st.subheader("Which panel technology fits you?")
        st.caption(
            "A transparent score across roof space, price, shading, roof "
            "reflectivity, heat, aging and your target offset."
        )
        shading_label = st.selectbox(
            "Shading on the array", ["None", "Low", "Moderate", "High"]
        )
        albedo_mid = sum(ROOF_ALBEDO[roof_type]) / 2
        panel_scores = score_panels(
            RecommendationInput(
                required_kwp=sizing.final_kwp,
                roof_area_m2=roof_m2,
                roof_albedo=albedo_mid,
                shading_level=shading_label.lower(),
                target_offset=offset,
            )
        )
        winner = panel_scores[0]
        st.success(
            f"Best fit: {winner.option.label} - {winner.match_pct:.0f}% weighted "
            f"match. Weakest factor: {FACTOR_LABELS[winner.weakest_factor]}."
        )
        st.table(
            [
                {
                    "Technology": score.option.label,
                    "Match": f"{score.match_pct:.0f}%",
                    "Strongest": FACTOR_LABELS[
                        max(score.factor_scores, key=score.factor_scores.get)
                    ],
                    "Weakest": FACTOR_LABELS[score.weakest_factor],
                }
                for score in panel_scores
            ]
        )
        with st.expander("See how each score is built"):
            st.table(
                [
                    {
                        "Technology": score.option.label,
                        "Match %": f"{score.match_pct:.0f}%",
                        "Roof": f"{score.factor_scores['roof_fit']:.0%}",
                        "Budget": f"{score.factor_scores['budget']:.0%}",
                        "Shading": f"{score.factor_scores['shading']:.0%}",
                        "Albedo": f"{score.factor_scores['albedo_mounting']:.0%}",
                        "Temp": f"{score.factor_scores['temperature']:.0%}",
                        "Degrad.": f"{score.factor_scores['degradation']:.0%}",
                        "Offset": f"{score.factor_scores['target_offset']:.0%}",
                    }
                    for score in panel_scores
                ]
            )
        st.caption(
            "Decision support, not a final design: this is a weighted matrix, not a "
            "trained model (20 field records cannot train one). Bifacial is "
            "penalised when shaded or flush-mounted."
        )

    # ======== Tab 4: load shifting ========
    with tab_shift:
        st.subheader("Use more of your own solar")
        st.caption(
            "Run heavy appliances while the sun is up. Under monthly net metering "
            "this mainly helps when you would otherwise export units - or with a "
            "smart-meter time-of-use discount."
        )
        appliance_by_label = {appliance.label: appliance for appliance in APPLIANCES}
        selected_labels = st.multiselect(
            "Appliances you can shift",
            list(appliance_by_label),
            default=["Washing machine", "Dishwasher"],
        )
        shift_share = st.slider("Share moved into solar hours", 0.0, 1.0, 0.5, 0.1)
        smart_meter = st.checkbox("Smart meter (time-of-use discount 11:00-17:00)")

        shifts = tuple(
            ApplianceShift(
                appliance_key=appliance_by_label[label].key,
                uses_per_day=appliance_by_label[label].typical_uses_per_day,
                shift_share=shift_share,
            )
            for label in selected_labels
        )
        shift_result = estimate_load_shift(
            LoadShiftInput(
                shifts=shifts,
                annual_generation_kwh=base_forecast.first_year_energy_kwh,
                annual_consumption_kwh=annual_consumption,
                marginal_rate_inr=marginal_rate_inr(effective_monthly_kwh),
                export_rate_inr=export_rate,
                baseline_annual_bill_inr=12
                * bill_breakdown(effective_monthly_kwh, effective_load_kw).total_inr,
                tou_concession_inr_per_kwh=0.60 if smart_meter else 0.0,
            )
        )
        shift_cols = st.columns(3)
        shift_cols[0].metric(
            "Shiftable energy", f"{shift_result.shiftable_kwh_per_day:.2f} kWh/day"
        )
        shift_cols[1].metric("Value per year", inr(shift_result.annual_value_inr))
        shift_cols[2].metric(
            "Bill reduction",
            (
                f"{shift_result.bill_reduction_pct:.2f}%"
                if shift_result.bill_reduction_pct is not None
                else "n/a"
            ),
        )
        for note in shift_result.notes:
            st.caption(note)

    # ======== Tab 5: report ========
    with tab_report:
        st.subheader("Before you install")
        monthly_surplus = (
            annual_export_kwh(
                base_forecast.first_year_energy_kwh, annual_consumption
            )
            / 12.0
        )
        advice = build_advice(
            shading_level=shading_label.lower(),
            offset=offset,
            system_kwp=sizing.final_kwp,
            payback_years=economics.payback_years,
            monthly_surplus_kwh=monthly_surplus,
            roof_limited="roof_limited" in sizing.flags,
            above_sanctioned_load="above_sanctioned_load" in sizing.flags,
            bifacial=winner.option.bifacial,
            roof_albedo=albedo_mid,
        )
        for priority, heading in (
            ("high", "Do first"),
            ("medium", "Worth doing"),
            ("info", "Good to know"),
        ):
            group = [item for item in advice if item.priority == priority]
            if not group:
                continue
            st.markdown(f"**{heading}**")
            for item in group:
                st.markdown(f"- **{item.title}** - {item.detail}")

        st.subheader("Download your report")
        st.caption(
            "A two-page PDF with your inputs, recommended size, 25-year chart, "
            "economics and sources."
        )
        report_data = ReportData(
            generated_on=date.today().isoformat(),
            monthly_consumption_kwh=effective_monthly_kwh,
            sanctioned_load_kw=effective_load_kw,
            roof_area_m2=roof_m2,
            roof_type=roof_type,
            target_offset=offset,
            technology_label=preset.label,
            psh=psh,
            pr=pr,
            sizing=sizing,
            forecasts=forecasts,
            preset=preset,
            economics=economics,
            export_rate_inr=export_rate,
            tariff_escalation=escalation_pct / 100.0,
            discount_rate=discount_pct / 100.0,
        )
        if st.button("Generate PDF report"):
            st.session_state["report_pdf"] = build_report_pdf(report_data)
        if "report_pdf" in st.session_state:
            st.download_button(
                "Download PDF report",
                data=st.session_state["report_pdf"],
                file_name="vadodara-solar-report.pdf",
                mime="application/pdf",
            )
            st.caption("Regenerate after changing inputs.")

        with st.expander("Year-by-year numbers"):
            st.dataframe(
                [
                    {
                        "Year": row.year,
                        "Generation (kWh)": round(row.generation_kwh),
                        "Savings (Rs)": round(row.savings_inr),
                        "O&M (Rs)": round(row.om_inr),
                        "Inverter (Rs)": round(row.inverter_inr),
                        "Cash flow (Rs)": round(row.cash_flow_inr),
                        "Cumulative (Rs)": round(row.cumulative_inr),
                    }
                    for row in economics.rows
                ],
                hide_index=True,
            )

        with st.expander("Where the numbers come from"):
            st.markdown(
                f"""
- Solar resource: **{psh:.2f} kWh/m2/day** horizontal GHI (NASA POWER 2001-2025;
  annual average {annual_average_psh():.2f}). Tilt gain is inside the PR.
- Performance ratio: **{pr:.2f}**, calibrated from the Phase 1 survey
  (`config/calibration.json`; admissible 0.65-0.85).
- Tariff: GERC FY2026-27 urban residential slabs plus FPPPA and 15% duty.
- Degradation: {preset.label}, first year {preset.first_year_loss:.0%}, base
  {preset.annual_degradation:.2%}/yr (Rahman et al. 2023, Energies 16, 3706).
- All formulas are registered with their sources in `docs/FORMULAS.md`.
                """
            )

    st.caption(
        "Estimates only, not financial advice. A grid-tied inverter does not provide "
        "backup during outages unless a battery is installed."
    )


if __name__ == "__main__":
    main()
