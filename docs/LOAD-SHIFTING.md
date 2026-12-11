# Load shifting guide

The guide tells a household **when to run each appliance so it uses its own solar power**, follows the options the person picks, and shows what that is worth. It is the Tips tab of the app (`ShiftGuide`), an Excel download, and three API routes. It sits beside the older shift estimate (F19-F24) and hourly plan (F34-F38); those are untouched.

## The finding that shapes everything

Gujarat residential **net metering sets imports off against exports over the billing cycle, not by the hour** (GERC; surplus is bought at Rs 2.25/unit). Over a month:

```
import - export = consumption - generation
```

That holds whatever the timing, so **moving a lossless load to midday leaves the monthly energy bill unchanged**. The older F19-F24 figure treats every moved unit as an avoided Rs 2.25 export, which is only true under *net billing* (hourly settlement, as in the draft DRES regulations).

So the guide reports two values for every result:

| Value | Meaning |
|---|---|
| **On your bill today** | Net metering, plus the 60 paise/unit ToU concession on 11:00-17:00 imports when a smart meter is present. |
| **If billing becomes hourly** | Net billing: hourly imports at the slab rates, exports credited at the export rate. Each unit used at home instead of exported is worth (import rate - export rate). |

Moving a loss-making load (geyser, AC pre-cool) **costs** money today, because the heat or cold lost while waiting is paid for in both regimes. The guide says so and tells the person to keep the usual time for those for now.

## What the guide does with the person's choices

| Input | Effect |
|---|---|
| Appliances picked, size, uses per week | Daily energy and run length per appliance (catalogue in `core/appliance_catalog.py`: washing machine, dishwasher, geyser, water pump, AC pre-cool, EV car, e-scooter; three sizes each). |
| Someone home in the daytime: most days / some days / rarely | Shapes the rest-of-house demand and how often a move is practical. |
| Timer or delay-start | Lifts availability for appliances that can run unattended (washer, dishwasher, geyser, pump, AC). It cannot bring a car home. |
| Smart meter | Adds the 60 paise ToU effect to the today value. |
| Willingness (25-100%) | The share of each appliance's use that is moved (capped at 75% for flexible appliances). |
| Custom hourly shape (API) | A 24-value home-use shape replaces the built-in one. |
| System size and monthly use | From the same calculation as the rest of the app (`annual_generation_kwh = schedule[0]`). |

## Model (F39-F52)

| ID | What | Where |
|---|---|---|
| F39 | Sun position and day shape: cos(zenith)^k at Vadodara (22.31 N, 73.18 E), 30-minute slots. | `core/day_model.py` |
| F40 | Clear / cloudy day mix per month (`CLEAR_DAY_SHARE`, cloudy day = 35% output), scaled so the month's mean equals the forecast energy. | `core/day_model.py` |
| F41 | Home demand shape by presence level and season (or the custom shape). | `core/day_model.py` |
| F42 | Appliance daily energy = uses per week / 7 x kWh per use x season weight. | `core/shift_planner.py` |
| F43 | Shiftable share = willingness x availability. | `core/appliance_catalog.py` |
| F44 | Rest-of-house demand = monthly use / days minus appliance energy. | `core/shift_planner.py` |
| F45 | Spare solar per slot = max(solar - demand, 0) (before the plan). | `core/shift_planner.py` |
| F46 | Best start: one start per appliance for the whole year, maximising annual-weighted solar coverage; ties go to the least stretched, closest to solar noon, least overlap with other moved loads. | `core/shift_planner.py` |
| F47 | Self-consumption and self-sufficiency before and after. | `core/shift_planner.py` |
| F48 | Value under net billing = bill(imports) - exports x export rate, before minus after. | `core/shift_planner.py` |
| F49 | Value under net metering = monthly net-metering bill before minus after (consumption raised by loss energy), plus 0.60 x change in 11-17 imports with a smart meter. | `core/shift_planner.py` |
| F50 | Loss energy = moved energy x loss factor (geyser 15%, AC 25%). | `core/appliance_catalog.py` |
| F51 | Evening grid use (17:00-23:00) and a battery size hint. | `core/shift_planner.py` |
| F52 | Willingness sweep at 0/25/50/75/100%. | `core/shift_planner.py` |

Chargers may be **stretched** (lower power over a longer run, up to 2x) so they follow the sun. The advice text is made in `core/shift_guide.py`; each recommendation carries a code (`run_at`, `run_if_billing_changes`, `ev_stretch`, `unlock_timer`, `smart_meter`, `suggest_add`, `monsoon`, `battery_hint`, `policy` and others) and parameters, so screens can translate it later.

## API

| Route | Purpose |
|---|---|
| `GET /api/shift/catalog` | Appliances, sizes, defaults, presence levels. |
| `POST /api/shift/guide` | Same body as `/api/calculate` plus `shift_items` (`key`, optional `size`, `uses_per_week`), `presence`, `automation`, `custom_shape`. Returns months, typical days, spare-solar map, per-appliance plan, summary, recommendations, suggestions, sensitivity, assumptions, sources. Unknown keys or sizes return 422. |
| `POST /api/shift/guide.xlsx` | The same guide as an Excel workbook. |

If `shift_items` is omitted the older `appliances` list is used, so existing callers keep working.

## Screens and files

React (`frontend/src/app/components/shift/`): `ShiftGuide.jsx` (questions, results, five views: Plan, Day, Year, Money, Excel), `ShiftCharts.jsx` (day chart, sun map, timeline, year chart, balance chart, money bars, willingness sweep), `useShiftConfig.js` (the guide's own saved answers, kept apart from the main profile so editing them never re-runs the sizing), `shiftFmt.js` (times and months in the person's language), `shift.css`.

Excel (`report/shift_xlsx.py`): Start here, Recommendations, Appliance plan (with 24-hour timeline), Typical day, Hourly data, Spare solar map (heat map), Year view, Money, What if, Assumptions - with native, editable Excel charts.

## Assumptions to check

* The ToU concession's application to net-metered homes is not stated in the tariff schedule. Confirm with MGVCL before relying on it.
* Day shapes are typical, not measured; sizes and weekly uses are starting points.
* The classic desktop view and the PDF report still show the older F19-F24 estimate. In the app's Money view that figure is labelled as the hourly-billing case.
* Hindi and Gujarati cover the screen text; the advice sentences from the engine and appliance size names are shown in English (a note says so).

## Sources

* GERC tariff schedule FY2026-27, clause 1.4 (ToU 60 paise, 11:00-17:00, smart meters), and the GERC press note on the FY2026-27 tariff orders.
* GERC order Pet. No. 1821 of 2019 (Rs 2.25/unit for rooftop surplus after billing-cycle set-off); Gujarat distributed RE regulations; explainer on billing-cycle settlement.
* IEA, India's electricity demand grows at night; winter use in Indian homes (6:30-10:30 morning peak); CLASP/BEE residential appliance survey.
* IIIT Hyderabad appliance-level study (geyser energy that can move); Energies 2020 on PV self-consumption in load-shifting simulations; TU Delft on hassle as a barrier.
* Appliance consumption: washing machine and dishwasher guides for India.

The full list with links is in `core/shift_guide.py` (`SOURCES`), the app's Money view and the workbook's Assumptions sheet.

## Tests

`backend/tests/test_shift_guide.py` (49 tests): day model, catalogue, availability, energy conservation, net-metering value zero for lossless moves, negative for geyser/AC, net-billing value positive and additive, smart-meter effect, windows and stretch limits, willingness monotonic, validation, the advice rules, the API (defaults, choices, errors, custom shape), `/api/calculate` unchanged, and the workbook's sheets and charts.
