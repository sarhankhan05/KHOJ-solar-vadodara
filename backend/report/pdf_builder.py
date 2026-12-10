"""Build the downloadable PDF report with reportlab Platypus.

The report is a presentation layer only: every number comes from the
already-tested engines in ``core/``. It contains:

1. Inputs and assumptions actually used.
2. Sizing result (S_demand, S_roof, S_final).
3. 25-year degradation chart (matplotlib, embedded as PNG).
4. Economics summary (subsidy, payback, NPV, IRR, LCOE).
5. Year-by-year cash-flow table.
6. Sources and disclaimer.

Formulas and their references are registered in ``docs/FORMULAS.md``.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from core.degradation import LifetimeForecast, TechnologyPreset
from core.finance import FinancialResult
from core.sizing import SizingResult


@dataclass(frozen=True)
class ReportData:
    """Everything the PDF needs, already computed by the engines."""

    generated_on: str
    monthly_consumption_kwh: float
    sanctioned_load_kw: float
    roof_area_m2: float
    roof_type: str
    target_offset: float
    technology_label: str
    psh: float
    pr: float
    sizing: SizingResult
    forecasts: dict[str, LifetimeForecast]
    preset: TechnologyPreset
    economics: FinancialResult
    export_rate_inr: float = 2.25
    tariff_escalation: float = 0.03
    discount_rate: float = 0.07
    sell_surplus: bool = False


def _inr(value: float) -> str:
    return f"Rs {value:,.0f}"


def _degradation_png(forecasts: dict[str, LifetimeForecast]) -> bytes:
    """Line chart of the three scenarios, rendered headless with matplotlib."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(figsize=(7.0, 2.5), dpi=150)
    years = [row.year for row in forecasts["base"].curve]
    styles = {
        "optimistic": ("--", "Optimistic"),
        "base": ("-", "Base"),
        "conservative": ("--", "Conservative"),
    }
    for key, (linestyle, label) in styles.items():
        forecast = forecasts[key]
        axes.plot(
            years,
            [row.energy_kwh for row in forecast.curve],
            linestyle,
            label=f"{label} ({forecast.annual_degradation:.2%}/yr)",
        )
    axes.set_xlabel("Year")
    axes.set_ylabel("Generation (kWh/yr)")
    axes.set_title("25-year generation scenarios")
    axes.grid(alpha=0.3)
    axes.legend(fontsize=7)
    figure.tight_layout()

    buffer = io.BytesIO()
    figure.savefig(buffer, format="png")
    plt.close(figure)
    return buffer.getvalue()


def _kv_table(rows: list[list[str]], font_size: float = 8.5) -> Table:
    table = Table(rows, hAlign="LEFT", colWidths=[52 * mm, 108 * mm])
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), font_size),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cccccc")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f2f2f2")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _year_table(economics: FinancialResult) -> Table:
    header = [
        "Year",
        "Generation (kWh)",
        "Savings (Rs)",
        "O&M (Rs)",
        "Inverter (Rs)",
        "Cash flow (Rs)",
        "Cumulative (Rs)",
    ]
    rows = [header]
    for row in economics.rows:
        rows.append(
            [
                str(row.year),
                f"{row.generation_kwh:,.0f}",
                f"{row.savings_inr:,.0f}",
                f"{row.om_inr:,.0f}",
                f"{row.inverter_inr:,.0f}",
                f"{row.cash_flow_inr:,.0f}",
                f"{row.cumulative_inr:,.0f}",
            ]
        )
    table = Table(rows, hAlign="LEFT", repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 6.5),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef5")),
                ("GRID", (0, 0), (-1, -1), 0.2, colors.HexColor("#cccccc")),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ]
        )
    )
    return table


def _footer(canvas, document) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.grey)
    canvas.drawString(
        16 * mm, 8 * mm, "Vadodara Solar Sizer - estimates only, not financial advice"
    )
    canvas.drawRightString(A4[0] - 16 * mm, 8 * mm, f"Page {document.page}")
    canvas.restoreState()


def build_report_pdf(data: ReportData) -> bytes:
    """Render the full report and return the PDF bytes."""
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title="Vadodara Solar Sizing Report",
        author="Vadodara Solar Sizer",
    )

    styles = getSampleStyleSheet()
    title = ParagraphStyle("Title2", parent=styles["Title"], fontSize=18, spaceAfter=2)
    heading = ParagraphStyle(
        "Heading2b", parent=styles["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=3
    )
    body = ParagraphStyle("Body2", parent=styles["BodyText"], fontSize=8.5, leading=11)
    small = ParagraphStyle("Small", parent=body, fontSize=7.5, textColor=colors.grey)

    roof_text = (
        f"{data.sizing.roof_kwp:.2f} kWp"
        if data.sizing.roof_kwp is not None
        else "not given"
    )
    payback_text = (
        f"{data.economics.payback_years:.1f} years"
        if data.economics.payback_years is not None
        else "never within 25 years"
    )
    irr_text = (
        f"{data.economics.irr:.1%}" if data.economics.irr is not None else "n/a"
    )

    story = [
        Paragraph("Vadodara Solar Sizing Report", title),
        Paragraph(
            "Residential rooftop assessment - MGVCL service area, Vadodara, Gujarat. "
            f"Generated {data.generated_on}.",
            body,
        ),
        Spacer(1, 4),
        Paragraph("Inputs", heading),
        _kv_table(
            [
                ["Monthly consumption", f"{data.monthly_consumption_kwh:,.0f} kWh"],
                ["Sanctioned load", f"{data.sanctioned_load_kw:.1f} kW"],
                [
                    "Shadow-free roof",
                    f"{data.roof_area_m2:,.1f} m2 ({data.roof_type})",
                ],
                [
                    "Target offset",
                    f"{data.target_offset:.0%} of annual consumption"
                    + (" (extra units sold to MGVCL)" if data.sell_surplus else ""),
                ],
                ["Panel technology", data.technology_label],
                [
                    "Solar resource / PR",
                    f"{data.psh:.2f} kWh/m2/day horizontal GHI; PR {data.pr:.2f}",
                ],
            ]
        ),
        Paragraph("Recommended system", heading),
        _kv_table(
            [
                ["S_demand (demand-driven)", f"{data.sizing.demand_kwp:.2f} kWp"],
                ["S_roof (roof-constrained)", roof_text],
                ["S_final (recommended)", f"{data.sizing.final_kwp:.2f} kWp"],
                [
                    "Specific yield",
                    f"{data.sizing.specific_yield_kwh_per_kwp:,.0f} kWh/kWp/yr",
                ],
                [
                    "Year-1 generation",
                    f"{data.forecasts['base'].first_year_energy_kwh:,.0f} kWh",
                ],
                [
                    "Year-25 retention",
                    f"{data.forecasts['base'].year25_retention_vs_nameplate:.1%} "
                    f"(warranty floor {data.preset.warranty_retention_at_25:.0%})",
                ],
            ]
        ),
        Paragraph("25-year generation", heading),
        Image(
            io.BytesIO(_degradation_png(data.forecasts)),
            width=170 * mm,
            height=61 * mm,
        ),
        Paragraph("Economics", heading),
        _kv_table(
            [
                ["Subsidy", _inr(data.economics.subsidy_inr)],
                ["Net cost after subsidy", _inr(data.economics.net_capex_inr)],
                ["Payback", payback_text],
                ["25-year NPV", _inr(data.economics.npv_inr)],
                ["IRR", irr_text],
                ["LCOE", f"Rs {data.economics.lcoe_inr_per_kwh:.2f}/kWh"],
                [
                    "25-year cumulative cash",
                    _inr(data.economics.final_cumulative_inr),
                ],
            ]
        ),
        Paragraph("Year-by-year projection", heading),
        _year_table(data.economics),
        Paragraph("Assumptions and sources", heading),
        Paragraph(
            "Solar resource: NASA POWER 2001-2025 GHI for Vadodara (22.31 N, 73.18 E); "
            "PSH is horizontal and tilt gain is absorbed into the performance ratio. "
            "Performance ratio: survey calibration target (0.65-0.85 admissible). "
            "Tariff: GERC FY2026-27 urban residential slabs plus FPPPA and 15% duty; "
            "fixed charges remain after solar. "
            f"Surplus export valued at Rs {data.export_rate_inr:.2f}/kWh. "
            "Subsidy: PM Surya Ghar (Rs 30,000/kW for the first 2 kW + Rs 18,000 for "
            "the third kW, capped at Rs 78,000). "
            f"Degradation: {data.preset.label}, first year {data.preset.first_year_loss:.1%}, "
            f"base {data.preset.annual_degradation:.2%}/yr (Rahman et al. 2023, "
            "Energies 16, 3706, doi:10.3390/en16093706). "
            f"Finance: tariff escalation {data.tariff_escalation:.0%}/yr, discount rate "
            f"{data.discount_rate:.0%}; one inverter replacement in year 12. "
            "All formulas are registered with their sources in docs/FORMULAS.md.",
            small,
        ),
        Spacer(1, 4),
        Paragraph(
            "Estimates only, not financial advice. Actual yield depends on shading, "
            "soiling, cleaning, inverter reliability and weather. A grid-tied inverter "
            "does not provide backup power during outages unless a battery is installed.",
            small,
        ),
    ]

    document.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()


__all__ = ["ReportData", "build_report_pdf"]
