# Architecture

> **Layout note:** the Python code now lives in `backend/` (`core/`, `billing/`, `survey/`, `report/`, `config/`, `scripts/`, `tests/`, `app.py`) and the React app in `frontend/`. Paths below are relative to `backend/` unless stated. The JSON API in `backend/api/` is described in [`REACT-FRONTEND.md`](REACT-FRONTEND.md).

## 1. Shape of the system

```
┌───────────────────────────────────────────────────────────────┐
│  UI layer                                                     │
│  - frontend/src/app/ (SolarScope React + Capacitor)           │
│  - frontend/src/classic/ (?view=classic dense view)           │
│  - backend/app.py (original Streamlit UI)                     │
└──────────────────────────┬────────────────────────────────────┘
                           │ HTTP JSON/PDF (backend/api/) or direct call
┌──────────────────────────▼────────────────────────────────────┐
│  Engines - core/  (pure Python, no UI, no pandas)             │
│  units · irradiance · sizing · degradation · tariff ·          │
│  finance · load_shift · load_profile · shift_planner · recommend · design      │
└──────────────────────────┬────────────────────────────────────┘
                           │
┌──────────────────────────▼────────────────────────────────────┐
│  Domain adapters                                              │
│  billing/  bill schema, validation, parser, multi-read OCR    │
│  survey/   workbook loader, PR calibration                    │
│  report/   PDF builder                                        │
└──────────────────────────┬────────────────────────────────────┘
                           │
┌──────────────────────────▼────────────────────────────────────┐
│  Artifacts and external data                                  │
│  config/calibration.json  ·  research/                        │
│  (external, never committed: Bills/, survey workbook)          │
└───────────────────────────────────────────────────────────────┘
```

The dependency arrow always points down. `core/` knows nothing about
Streamlit, pandas, files or the network, so every engine can be unit-tested
with plain `unittest` and reused from a notebook or a script.

## 2. Request lifecycle

1. **Input.** The sidebar collects bill units, sanctioned load, roof area,
   roof type, target offset and panel technology. Optionally, a bill is
   uploaded: `billing.bill_ocr` extracts text, `billing.bill_parser` maps it to
   a `MGVCLBill`, `billing.validation` cross-checks it. The values are only
   used after the user ticks "I checked these values" and presses
   "Use bill values".
2. **Sizing.** `core.sizing.size_system` computes `S_demand`, `S_roof` and
   `S_final` (F1-F3).
3. **Yield.** `core.degradation.scenario_forecasts` builds the optimistic /
   base / conservative 25-year curves for the chosen technology (F4-F7).
4. **Money.** `core.finance.run_financial_model` runs the monthly net-metering
   loop with the escalated GERC tariff, subsidy, O&M and inverter replacement,
   then computes payback, NPV, IRR and LCOE (F8-F18).
5. **Advice.** `core.recommend.score_panels` ranks the technologies (F29);
   `core.load_shift.estimate_load_shift` values appliance shifting (F19-F24).
   When the user opens the hourly plan in the Tips tab, the separate request
   `POST /api/load-profile` calls `core.load_profile.build_profile` (F34-F38)
   to place the shiftable energy in the sunny hours; it is not part of
   `/api/calculate`. The Tips tab's load shifting guide calls
   `POST /api/shift/guide` (`core.shift_planner` + `core.shift_guide`, F39-F52,
   see `docs/LOAD-SHIFTING.md`), also separate from `/api/calculate`.
6. **Output.** The UI renders the summary and tabs; `report.pdf_builder`
   turns the same computed objects into the downloadable PDF.

## 3. Design decisions

| # | Decision | Why | Alternative rejected |
|---|---|---|---|
| 1 | Pure `core/` with typed dataclasses | Testable without a UI; no hidden state; reusable in scripts | Business logic inside Streamlit callbacks |
| 2 | PSH is horizontal GHI and tilt gain lives inside PR | Prevents double counting the ~5% tilt gain | Mixing tilt-adjusted PSH with an uncalibrated PR |
| 3 | Monthly net metering, not annual | Gujarat nets imports and exports within the billing cycle; only the monthly surplus earns Rs 2.25 | Annual netting (overstates value) |
| 4 | Self-consumed units valued at the marginal slab, not the average bill rate | Solar avoids the next unit's energy + FPPPA + duty, not fixed charges | Average Rs/kWh |
| 5 | Warranty baselines plus climate bands, never a "measured" degradation rate | 20 one-time snapshots cannot measure degradation; age is confounded with technology | Fitting a degradation slope to the survey |
| 6 | PR calibration is an offline artifact (`config/calibration.json`) | Reproducible, auditable, fast at runtime, no workbook in the app | Reading the Excel on every run |
| 7 | OCR is never on the critical path | Photos fail; a wrong digit must not silently size a system | Auto-applying parsed values |
| 8 | Weighted matrix for panel choice | 20 unlabelled records cannot train or validate a model | ML classifier |
| 9 | Policy constants in one dated place | Tariffs and subsidies change quarterly | Inline rupee literals |
| 10 | Local-first, no database | Privacy of bills and zero deployment complexity for a student project | Server-side storage |
| 11 | Positive offset is an explicit opt-in (`allow_surplus` in the engine, `sell_surplus` in the API) | Sizing above 100 % changes the economics (extra units earn only the export rate), so the default keeps the 100 % ceiling and the 50-100 % results unchanged | Raising the global limit to 150 % |
| 12 | The hourly load-shifting plan is a separate engine and endpoint, and reports energy and timing only | Under monthly net metering a self-consumed unit is not automatically a saving, so the rupee value stays with `load_shift.py` (F19-F24) and the plan never shows a second money figure | Folding hourly maths into `load_shift.py`, or valuing every shifted kWh at the import rate |

## 4. Extending the system

- **New tariff year:** update `DEFAULT_TARIFF` in `core/tariff.py` (dated
  comment) and its boundary tests.
- **New bill layout:** add label patterns in `billing/bill_parser.py`, a
  synthetic fixture in `tests/test_bill_parser.py`, and register fields in
  `billing/schemas.py` if needed.
- **New panel technology:** add a `PanelOption` in `core/recommend.py` and a
  `TechnologyPreset` in `core/degradation.py`.
- **Hourly plan shapes:** the 6 AM-6 PM demand and solar shapes and the
  40 % daytime share are constants at the top of `core/load_profile.py`; change
  them there and update the test that checks they sum correctly.
- **New formula:** implement it in `core/`, add a row to
  `docs/FORMULAS.md`, and a unit test with a hand-computed expected value.
- **New field-survey batch:** replace the workbook, rerun
  `scripts/build_calibration.py`, review the printed flags, commit the new
  `config/calibration.json`.

## 5. Known limits

- One-time survey snapshots give a PR estimate with a wide confidence
  interval (±0.03-0.04), not a continuous performance monitor.
- Monthly consumption is assumed uniform when only an annual figure is
  available; the seasonal generation shape is modelled but the load shape
  is not. The hourly plan uses one typical daytime demand curve and one
  sunny-day solar curve (scaled to the month's output), not measurements of
  the home.
- Positive offset is capped at 150 %, limited by the roof, and not checked
  against MGVCL's written rules for the sanctioned load; confirm those with
  MGVCL before buying a larger system.
- Photo OCR on angled, low-contrast bills is best-effort (see
  `docs/DATA-AND-PRIVACY.md`).
- The degradation presets are literature- and warranty-based; they are not a
  physics simulation of this specific module.
