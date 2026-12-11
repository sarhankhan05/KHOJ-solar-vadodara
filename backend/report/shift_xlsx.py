"""Excel workbook of the load-shifting guide (optional download).

Ten sheets, each with a plain heading and, where a picture helps, a native
Excel chart that stays editable:

``Start here``        what this is, the headline numbers, how to read the rest
``Recommendations``   the prioritised list, in plain sentences
``Appliance plan``    best time, cover, units and rupees per appliance, plus a 24-hour timeline
``Typical day``       hour-by-hour solar and home use, whole year and three seasons
``Hourly data``       the same by month in one long table (for filtering or pivoting)
``Spare solar map``   a month x hour heat map of unused solar
``Year view``         twelve months: solar, demand, self-use, evening grid use
``Money``             value today and under net billing, by appliance
``What if``           how the result changes with willingness to shift
``Assumptions``       every assumption and source behind the numbers

The workbook is built from ``api.service.shift_guide`` output, so it can never
disagree with the app.
"""

from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.series import SeriesLabel
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

NAVY, SUN, LEAF, GREY = "0E2247", "F08A00", "12805A", "9FB4D6"
_HEAD = PatternFill("solid", fgColor=NAVY)
_HEAD_FONT = Font(bold=True, color="FFFFFF")
_THIN = Side(style="thin", color="D5DEEE")
_BOX = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_PRIORITY = {1: ("Do first", "DCF5EA"), 2: ("Worth doing", "FFF3D6"), 3: ("Good to know", "EEF3FB")}
_HOURS = [f"{h % 12 or 12} {'AM' if h < 12 else 'PM'}" for h in range(24)]


def _clock(hour: float | None) -> str:
    if hour is None:
        return "-"
    minutes = int(round(hour * 60)) % (24 * 60)
    h, m = divmod(minutes, 60)
    return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def _header(ws, row: int, labels: list[str], start_col: int = 1) -> None:
    for i, label in enumerate(labels):
        c = ws.cell(row=row, column=start_col + i, value=label)
        c.fill, c.font, c.border = _HEAD, _HEAD_FONT, _BOX
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")


def _title(ws, text: str, note: str | None = None) -> int:
    ws["A1"] = text
    ws["A1"].font = Font(bold=True, size=15, color=NAVY)
    row = 2
    if note:
        ws["A2"] = note
        ws["A2"].font = Font(italic=True, color="46556F")
        ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells("A2:H2")
        ws.row_dimensions[2].height = 34
        row = 3
    return row + 1


def _widths(ws, widths: dict[str, float]) -> None:
    for col, w in widths.items():
        ws.column_dimensions[col].width = w


def _pct(v: float | None) -> float | None:
    return None if v is None else round(v, 1)


def _style_chart(chart, title: str, y_title: str, x_title: str | None = None, w: float = 18, h: float = 8.5) -> None:
    chart.title = title
    chart.y_axis.title = y_title
    if x_title:
        chart.x_axis.title = x_title
    chart.width, chart.height = w, h
    # openpyxl hides axes in newer Excel unless told otherwise
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.legend.position = "b"


def _color(series, color: str, line: bool = False, width: int = 28000) -> None:
    if line:
        series.graphicalProperties.line.solidFill = color
        series.graphicalProperties.line.width = width
        series.smooth = False
    else:
        series.graphicalProperties.solidFill = color
        series.graphicalProperties.line.solidFill = color


def _name(series, text: str) -> None:
    series.tx = SeriesLabel(v=text)


def build_shift_xlsx(g: dict[str, Any]) -> bytes:
    """``g`` is the dict returned by ``api.service.shift_guide``."""
    wb = Workbook()
    s = g["summary"]
    inputs = g["inputs"]

    # ---- 1. Start here ---------------------------------------------------------
    ws = wb.active
    ws.title = "Start here"
    r = _title(ws, "SolarScope load-shifting guide",
               "When to run your appliances so they use your own solar power, and what that is worth. "
               "Every number is an estimate from typical day shapes, not a measurement of your home.")
    rows = [
        ("Your solar system", f"{g['system']['kwp']:.2f} kW, about {g['system']['annual_generation_kwh']:,.0f} units a year"),
        ("Monthly use", f"{inputs['monthly_kwh']:,.0f} units"),
        ("Someone home in the day", {"mostly": "Most days", "sometimes": "Some days", "rarely": "Rarely"}[inputs["presence"]]),
        ("Timer / delay-start used", "Yes" if inputs["automation"] else "No"),
        ("Smart meter", "Yes" if inputs["smart_meter"] else "No"),
        ("How much you are willing to move", f"{inputs['willingness'] * 100:.0f}%"),
        ("", ""),
        ("Solar you use yourself, before", f"{s['self_consumption_before_pct']:.0f}%" if s["self_consumption_before_pct"] is not None else "-"),
        ("Solar you use yourself, after the plan", f"{s['self_consumption_after_pct']:.0f}%" if s["self_consumption_after_pct"] is not None else "-"),
        ("Units moved into the sun each day", round(s["moved_kwh_day"], 2)),
        ("Value on your bill today (net metering), Rs a year", round(s["value_net_metering_inr"])),
        ("Value if billing moves to net billing, Rs a year", round(s["value_net_billing_inr"])),
        ("Evening grid use after the plan (5-11 PM), units a day", round(s["evening_import_after_kwh_day"], 2)),
    ]
    for label, value in rows:
        ws.cell(row=r, column=1, value=label).font = Font(bold=bool(label))
        ws.cell(row=r, column=2, value=value)
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="Why two money figures?").font = Font(bold=True, color=NAVY)
    r += 1
    why = next((x["text"] for x in g["recommendations"] if x["code"] == "policy"), "")
    ws.cell(row=r, column=1, value=why).alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
    ws.row_dimensions[r].height = 80
    r += 2
    ws.cell(row=r, column=1, value="Sheets").font = Font(bold=True, color=NAVY)
    for name, what in (
        ("Recommendations", "what to do first, in plain sentences"),
        ("Appliance plan", "best time and value for each appliance, with a 24-hour timeline"),
        ("Typical day", "hour-by-hour solar and home use"),
        ("Hourly data", "the same, every month, as one table"),
        ("Spare solar map", "when the sun is free, by month and hour"),
        ("Year view", "the twelve months side by side"),
        ("Money", "value today and under net billing"),
        ("What if", "how the result changes with how much you move"),
        ("Assumptions", "assumptions and sources"),
    ):
        r += 1
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=what)
    _widths(ws, {"A": 54, "B": 70})

    # ---- 2. Recommendations ----------------------------------------------------
    ws = wb.create_sheet("Recommendations")
    r = _title(ws, "What to do", "In order of priority. Each line is an estimate for your answers.")
    _header(ws, r, ["Priority", "Appliance", "Recommendation"])
    labels = {a["key"]: a["label"] for a in g["appliances"]} | {a["key"]: a["label"] for a in g["catalog"]}
    for rec in g["recommendations"]:
        r += 1
        name, fill = _PRIORITY[rec["priority"]]
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=labels.get(rec["appliance"], "Whole home" if rec["appliance"] is None else rec["appliance"]))
        ws.cell(row=r, column=3, value=rec["text"]).alignment = Alignment(wrap_text=True, vertical="top")
        for c in range(1, 4):
            ws.cell(row=r, column=c).fill = PatternFill("solid", fgColor=fill)
            ws.cell(row=r, column=c).border = _BOX
            ws.cell(row=r, column=c).alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[r].height = max(32, 16 * (len(rec["text"]) // 95 + 1))
    _widths(ws, {"A": 14, "B": 28, "C": 100})
    ws.freeze_panes = ws.cell(row=4, column=1)

    # ---- 3. Appliance plan --------------------------------------------------------
    ws = wb.create_sheet("Appliance plan")
    r = _title(ws, "Appliance plan", "One start time for the whole year, chosen to get the most solar over clear and cloudy days.")
    cols = ["Appliance", "Size", "Uses a week", "Units a run", "Best start", "Finish", "Charging / running power (kW)",
            "Solar covers", "Days it is practical", "Units moved a year", "Solar units gained a year",
            "Extra units a year", "Value today (net metering), Rs", "Value if net billing, Rs", "How", "Watch out"]
    _header(ws, r, cols)
    ws.row_dimensions[r].height = 48
    first = r + 1
    for a in g["appliances"]:
        r += 1
        vals = [a["label"], a["size_label"], a["uses_per_week"], round(a["kwh_per_use"], 2), _clock(a["start_hour"]),
                _clock(a["end_hour"]), round(a["run_power_kw"], 2), _pct(a["coverage_pct"]), round(a["availability"] * 100),
                round(a["moved_kwh_year"]), round(a["solar_kwh_year"]), round(a["extra_kwh_year"]),
                round(a["value_net_metering_inr"]), round(a["value_net_billing_inr"]), a["tip"], a["caution"]]
        for i, v in enumerate(vals, start=1):
            c = ws.cell(row=r, column=i, value=v)
            c.border = _BOX
            c.alignment = Alignment(wrap_text=True, vertical="top")
    r += 2
    ws.cell(row=r, column=1, value="24-hour timeline").font = Font(bold=True, size=13, color=NAVY)
    r += 1
    ws.cell(row=r, column=1, value="Orange = run here. Grey = when it usually runs today.").font = Font(italic=True, color="46556F")
    r += 1
    _header(ws, r, ["Appliance"] + _HOURS)
    for a in g["appliances"]:
        r += 1
        ws.cell(row=r, column=1, value=a["label"]).border = _BOX
        for h in range(24):
            cell = ws.cell(row=r, column=2 + h)
            cell.border = _BOX
            run = a["start_hour"] is not None and a["start_hour"] < h + 1 and a["end_hour"] > h
            if run:
                cell.fill = PatternFill("solid", fgColor=SUN)
                cell.value = "run"
                cell.font = Font(bold=True, color="FFFFFF", size=9)
                cell.alignment = Alignment(horizontal="center")
            elif a["habitual_hours"][h] >= 0.05:
                cell.fill = PatternFill("solid", fgColor="D5DEEE")
    _widths(ws, {"A": 30, "B": 22, **{get_column_letter(c): 13 for c in range(3, 15)}, "O": 52, "P": 52})
    ws.freeze_panes = ws.cell(row=first, column=2)

    # ---- 4. Typical day ------------------------------------------------------------
    ws = wb.create_sheet("Typical day")
    r = _title(ws, "A typical day, hour by hour", "Units per hour. Green is solar power; grey is the home before the plan; orange is the home after.")
    td = g["typical_days"]
    days = [m["days"] for m in g["months"]]

    def year_avg(field: str) -> list[float]:
        return [sum(td[m][field][h] * days[m] for m in range(12)) / sum(days) for h in range(24)]

    blocks = [("Whole year (average day)", {f: year_avg(f) for f in ("solar", "demand_before", "demand_after")}),
              ("Summer (an average day in May)", td[4]), ("Monsoon (an average day in July)", td[6]),
              ("Winter (an average day in December)", td[11])]
    col_start = 1
    for title, data in blocks:
        ws.cell(row=r, column=col_start, value=title).font = Font(bold=True, color=NAVY)
        _header(ws, r + 1, ["Hour", "Solar", "Home before", "Home after"], col_start)
        for h in range(24):
            row = r + 2 + h
            ws.cell(row=row, column=col_start, value=_HOURS[h])
            ws.cell(row=row, column=col_start + 1, value=round(data["solar"][h], 3))
            ws.cell(row=row, column=col_start + 2, value=round(data["demand_before"][h], 3))
            ws.cell(row=row, column=col_start + 3, value=round(data["demand_after"][h], 3))
        ch = LineChart()
        _style_chart(ch, title, "Units per hour", None, w=15, h=7.5)
        cats = Reference(ws, min_col=col_start, min_row=r + 2, max_row=r + 25)
        for off, colr, nm in ((1, LEAF, "Solar"), (2, GREY, "Home before"), (3, SUN, "Home after")):
            ch.add_data(Reference(ws, min_col=col_start + off, min_row=r + 1, max_row=r + 25), titles_from_data=True)
            _color(ch.series[-1], colr, line=True)
        ch.set_categories(cats)
        ws.add_chart(ch, f"{get_column_letter(col_start + 5)}{r}")
        r += 28
    _widths(ws, {"A": 11, "B": 10, "C": 13, "D": 12})

    # ---- 5. Hourly data ---------------------------------------------------------
    ws = wb.create_sheet("Hourly data")
    _header(ws, 1, ["Month", "Hour", "Hour no.", "Solar", "Home before", "Home after", "Grid import before",
                    "Grid import after", "Exported before", "Exported after"])
    for m, day in enumerate(td):
        for h in range(24):
            ws.append([day["month"], _HOURS[h], h, round(day["solar"][h], 3), round(day["demand_before"][h], 3),
                       round(day["demand_after"][h], 3), round(day["import_before"][h], 3), round(day["import_after"][h], 3),
                       round(day["export_before"][h], 3), round(day["export_after"][h], 3)])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:J{ws.max_row}"
    _widths(ws, {c: 15 for c in "ABCDEFGHIJ"})

    # ---- 6. Spare solar map -------------------------------------------------------
    ws = wb.create_sheet("Spare solar map")
    r = _title(ws, "When the sun is free", "Units of solar power per hour that the home does not use on a typical day (before the plan). Darker = more room to run appliances.")
    _header(ws, r, ["Month"] + _HOURS)
    for m, row_vals in enumerate(g["spare_solar"]):
        ws.cell(row=r + 1 + m, column=1, value=g["months"][m]["month"]).border = _BOX
        for h in range(24):
            c = ws.cell(row=r + 1 + m, column=2 + h, value=round(row_vals[h], 2))
            c.number_format = "0.0"
            c.border = _BOX
    ws.conditional_formatting.add(
        f"B{r + 1}:Y{r + 12}",
        ColorScaleRule(start_type="min", start_color="FFFFFF", mid_type="percentile", mid_value=60, mid_color="BFE8D5", end_type="max", end_color=LEAF),
    )
    _widths(ws, {"A": 10, **{get_column_letter(c): 7 for c in range(2, 26)}})

    # ---- 7. Year view ---------------------------------------------------------------
    ws = wb.create_sheet("Year view")
    r = _title(ws, "The year, month by month", "Daily averages for each month.")
    head = ["Month", "Solar (units a day)", "Home use (units a day)", "Solar used at home before (%)", "Solar used at home after (%)",
            "Home powered by solar before (%)", "Home powered by solar after (%)", "Grid import before (units a day)",
            "Grid import after (units a day)", "Exported before (units a day)", "Exported after (units a day)",
            "Evening grid use before, 5-11 PM", "Evening grid use after, 5-11 PM", "Clear days (share)"]
    _header(ws, r, head)
    ws.row_dimensions[r].height = 62
    top = r
    for mo in g["months"]:
        r += 1
        vals = [mo["month"], round(mo["solar_kwh_day"], 2), round(mo["demand_kwh_day"], 2), _pct(mo["self_consumption_before_pct"]),
                _pct(mo["self_consumption_after_pct"]), _pct(mo["self_sufficiency_before_pct"]), _pct(mo["self_sufficiency_after_pct"]),
                round(mo["import_before_kwh_day"], 2), round(mo["import_after_kwh_day"], 2), round(mo["export_before_kwh_day"], 2),
                round(mo["export_after_kwh_day"], 2), round(mo["evening_import_before_kwh_day"], 2),
                round(mo["evening_import_after_kwh_day"], 2), round(mo["clear_day_share"], 2)]
        for i, v in enumerate(vals, start=1):
            ws.cell(row=r, column=i, value=v).border = _BOX
    cats = Reference(ws, min_col=1, min_row=top + 1, max_row=top + 12)
    c1 = LineChart()
    _style_chart(c1, "Solar made and home use, each month", "Units a day", w=17, h=8)
    for col, colr in ((2, LEAF), (3, GREY)):
        c1.add_data(Reference(ws, min_col=col, min_row=top, max_row=top + 12), titles_from_data=True)
        _color(c1.series[-1], colr, line=True)
    c1.set_categories(cats)
    ws.add_chart(c1, f"A{r + 3}")
    c2 = BarChart()
    _style_chart(c2, "Solar used at home, before and after", "Per cent", w=17, h=8)
    for col, colr in ((4, GREY), (5, SUN)):
        c2.add_data(Reference(ws, min_col=col, min_row=top, max_row=top + 12), titles_from_data=True)
        _color(c2.series[-1], colr)
    c2.set_categories(cats)
    ws.add_chart(c2, f"H{r + 3}")
    c3 = BarChart()
    _style_chart(c3, "Grid use between 5 and 11 PM", "Units a day", w=17, h=8)
    for col, colr in ((12, GREY), (13, SUN)):
        c3.add_data(Reference(ws, min_col=col, min_row=top, max_row=top + 12), titles_from_data=True)
        _color(c3.series[-1], colr)
    c3.set_categories(cats)
    ws.add_chart(c3, f"A{r + 21}")
    _widths(ws, {"A": 10, **{get_column_letter(c): 15 for c in range(2, 15)}})
    ws.freeze_panes = ws.cell(row=top + 1, column=2)

    # ---- 8. Money -------------------------------------------------------------------
    ws = wb.create_sheet("Money")
    r = _title(ws, "What the plan is worth",
               "Today's net metering sets off imports and exports over the whole month, so timing barely changes your bill. "
               "Net billing (hourly) is shown for what is at stake if the rule changes.")
    _header(ws, r, ["Appliance", "Units moved a year", "Solar units gained a year", "Extra units a year (heat or cold lost)",
                    "Value on your bill today, Rs a year", "Value if net billing, Rs a year"])
    ws.row_dimensions[r].height = 48
    top = r
    for a in g["appliances"]:
        r += 1
        for i, v in enumerate([a["label"], round(a["moved_kwh_year"]), round(a["solar_kwh_year"]), round(a["extra_kwh_year"]),
                               round(a["value_net_metering_inr"]), round(a["value_net_billing_inr"])], start=1):
            ws.cell(row=r, column=i, value=v).border = _BOX
    r += 1
    ws.cell(row=r, column=1, value="Total").font = Font(bold=True)
    for col in range(2, 7):
        letter = get_column_letter(col)
        c = ws.cell(row=r, column=col, value=f"=SUM({letter}{top + 1}:{letter}{r - 1})")
        c.font = Font(bold=True)
        c.border = _BOX
    if g["appliances"]:
        ch = BarChart()
        _style_chart(ch, "Value by appliance", "Rs a year", w=18, h=8.5)
        for col, colr in ((5, GREY), (6, SUN)):
            ch.add_data(Reference(ws, min_col=col, min_row=top, max_row=top + len(g["appliances"])), titles_from_data=True)
            _color(ch.series[-1], colr)
        ch.set_categories(Reference(ws, min_col=1, min_row=top + 1, max_row=top + len(g["appliances"])))
        ws.add_chart(ch, f"A{r + 3}")
    r += 20
    notes = [
        f"The older whole-year estimate used elsewhere in the app (Rs {g.get('simple_estimate_inr', 0):,.0f} a year) assumes every moved unit would otherwise be exported at the low export rate. "
        "That is only true under net billing, so treat it as the net-billing case, not as a saving on today's bill.",
        "A negative 'today' figure means moving that appliance costs extra energy that net metering does not repay.",
    ]
    for n in notes:
        ws.cell(row=r, column=1, value=n).alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
        ws.row_dimensions[r].height = 48
        r += 1
    _widths(ws, {"A": 32, **{c: 20 for c in "BCDEF"}})

    # ---- 9. What if -----------------------------------------------------------------
    ws = wb.create_sheet("What if")
    r = _title(ws, "What if you moved more (or less)?", "The same plan at five levels of willingness.")
    _header(ws, r, ["Willingness (%)", "Solar used at home (%)", "Units moved a day", "Value today, Rs a year", "Value if net billing, Rs a year"])
    ws.row_dimensions[r].height = 36
    top = r
    for row in g["sensitivity"]:
        r += 1
        for i, v in enumerate([row["share_pct"], _pct(row["self_consumption_pct"]), round(row["moved_kwh_day"], 2),
                               round(row["value_net_metering_inr"]), round(row["value_net_billing_inr"])], start=1):
            ws.cell(row=r, column=i, value=v).border = _BOX
    if g["sensitivity"]:
        n = len(g["sensitivity"])
        ch = LineChart()
        _style_chart(ch, "Solar used at home as willingness grows", "Per cent", "Willingness (%)", w=16, h=8)
        ch.add_data(Reference(ws, min_col=2, min_row=top, max_row=top + n), titles_from_data=True)
        _color(ch.series[0], LEAF, line=True)
        ch.set_categories(Reference(ws, min_col=1, min_row=top + 1, max_row=top + n))
        ws.add_chart(ch, f"A{r + 3}")
        ch2 = BarChart()
        _style_chart(ch2, "Value if billing moves to net billing", "Rs a year", "Willingness (%)", w=16, h=8)
        ch2.add_data(Reference(ws, min_col=5, min_row=top, max_row=top + n), titles_from_data=True)
        _color(ch2.series[0], SUN)
        ch2.set_categories(Reference(ws, min_col=1, min_row=top + 1, max_row=top + n))
        ws.add_chart(ch2, f"H{r + 3}")
    _widths(ws, {c: 22 for c in "ABCDE"})

    # ---- 10. Assumptions -------------------------------------------------------------
    ws = wb.create_sheet("Assumptions")
    r = _title(ws, "Assumptions and sources")
    ws.cell(row=r, column=1, value="Assumptions").font = Font(bold=True, color=NAVY)
    for text in g["assumptions"]:
        r += 1
        ws.cell(row=r, column=1, value=text).alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[r].height = max(30, 15 * (len(text) // 110 + 1))
    r += 2
    ws.cell(row=r, column=1, value="Sources").font = Font(bold=True, color=NAVY)
    for src in g["sources"]:
        r += 1
        ws.cell(row=r, column=1, value=src["title"]).alignment = Alignment(wrap_text=True, vertical="top")
        link = ws.cell(row=r, column=2, value=src["url"])
        link.hyperlink = src["url"]
        link.font = Font(color="0563C1", underline="single")
        ws.row_dimensions[r].height = 32
    _widths(ws, {"A": 110, "B": 70})

    for sheet in wb.worksheets:  # print-friendly: landscape, one page wide
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


__all__ = ["build_shift_xlsx"]
