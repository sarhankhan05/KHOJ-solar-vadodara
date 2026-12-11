# React frontend and API

The project is split into a Python **backend** and a React **frontend**. The
calculation logic did not move or change: the React app asks the backend for
numbers and draws them.

```
┌────────────────────────────┐   JSON over HTTP   ┌────────────────────────────────┐
│ frontend/  (React + Vite)  │ ─────────────────▶ │ backend/api/  (FastAPI)        │
│ inputs, tabs, charts       │ ◀───────────────── │ thin layer: no formulas        │
└────────────────────────────┘                    └───────────────┬────────────────┘
                                                                  │ calls
                                                  ┌───────────────▼────────────────┐
                                                  │ core/ billing/ survey/ report/ │
                                                  │ (unchanged engines)            │
                                                  └────────────────────────────────┘
```

`backend/app.py` (Streamlit) still works and calls the same engines. The two
front ends are interchangeable; neither contains calculations.

## Running it

See the Quick start in the [README](../README.md). In short: `uvicorn
api.main:app --reload --port 8000` in `backend/`, `npm run dev` in `frontend/`.

## API

| Method and path | What it does |
|---|---|
| `GET /api/health` | Liveness check |
| `GET /api/meta` | Defaults, input ranges, technologies, roof types, appliances and labels the frontend needs to draw its inputs |
| `POST /api/calculate` | Runs every engine for one set of inputs and returns the whole result set |
| `POST /api/report` | Returns the two-page PDF for the same inputs |
| `POST /api/load-profile` | Optional. Hour-by-hour load-shifting plan for the same inputs plus `month` (0 = whole year, 1-12 = that month). Returns the 6 AM-6 PM demand, solar and shifted-load rows, the best time to run each appliance and the energy summary. It reads the same calculation but changes nothing in `/api/calculate` |
| `GET /api/shift/catalog`, `POST /api/shift/guide`, `POST /api/shift/guide.xlsx` | The load shifting guide in the Tips tab: appliance catalogue, the plan from the person's own choices, and its Excel workbook. See `docs/LOAD-SHIFTING.md` |
| `POST /api/load-profile.xlsx` | The same plan as an Excel workbook (Summary, Hourly, Schedule sheets) |
| `POST /api/bill/scan` | Reads an MGVCL bill (multipart `file`, or form field `text`) and returns the parsed fields, confidence and validation issues. The bill is processed in memory and never stored |

Interactive documentation is generated at `/docs` when the backend is running.

### `POST /api/calculate` request

All fields are optional; omitted fields use the defaults from `/api/meta`.

| Field | Default | Range |
|---|---|---|
| `monthly_kwh` | 379.25 | > 0 |
| `load_kw` | 7.0 | > 0 |
| `roof_m2` | 105.88 | 1 to 2000 |
| `roof_type` | Bare concrete | one of `/api/meta` roof types |
| `offset_pct` | 85 | 50 to 100; 101 to 150 only with `sell_surplus` |
| `sell_surplus` | false | true sizes above 100 % and sells the extra units to MGVCL (positive offset). `offset_pct` above 100 without it returns 422 |
| `technology` | `mono_perc` | key from `/api/meta` |
| `psh` / `pr` | annual average / calibrated | 3 to 8 / 0.5 to 0.95 |
| `area_per_kwp`, `capex_per_kwp`, `export_rate`, `escalation_pct`, `discount_pct` | 7.0, 60000, 2.25, 3, 7 | as the sidebar |
| `shading` | None | None, Low, Moderate, High |
| `appliances`, `shift_share`, `smart_meter` | washing machine + dishwasher, 0.5, false | load-shifting tab |

`monthly_kwh` and `load_kw` are only required to be positive because a
confirmed bill can supply values outside the manual input limits; the engine's
own validation is the final check. Bad input returns HTTP 422 with a readable
`detail` message.

### Response sections

`inputs`, `summary` (the three headline answers), `sizing`, `hardware`,
`forecast` (25-year curves and warranty floor), `economics` (including the
cash-position series and year-by-year rows), `offset` (the NPV sweep and best
value; 50-150 % when `sell_surplus` is on), `panels`, `revenue` (year-1 units
sold to MGVCL, the income, its share of the saving; `enabled` is false in the
normal mode), `load_shift` and `advice`. The shapes follow the engine
dataclasses, so a new engine field appears in the response by adding it to the
dataclass.

## How the code is organised

| File | Role |
|---|---|
| `backend/api/service.py` | Calls the engines in the same order as `main()` in `app.py` and shapes the results. Nothing here calculates physics, tariffs or money |
| `backend/api/schemas.py` | Request model with the same ranges as the Streamlit widgets |
| `backend/api/main.py` | Routes, CORS for the dev server, and serving `frontend/dist` when it exists |
| `frontend/src/App.jsx` | Holds the inputs, calls the API (debounced) and lays out the page |
| `frontend/src/components/` | Sidebar, bill scan, the headline answers, the five tabs and the charts |
| `frontend/src/app/components/shift/` | The load shifting guide in the Tips tab (`ShiftGuide.jsx`, `ShiftCharts.jsx`, `useShiftConfig.js`, `shiftFmt.js`, `shift.css`). Replaces the older shift card and `HourlyPlan` in Tips; those files remain but are no longer shown |
| `frontend/src/app/components/HourlyPlan.jsx` | The optional hour-by-hour plan in the Tips tab. Loads on its own from `/api/load-profile`; if the request fails it shows one line and the rest of the tab is unaffected |
| `frontend/src/api.js` | The only place that talks to the backend |
| `frontend/src/format.js` | Display formatting (Indian digit grouping, payback text) |

## Keeping the two front ends honest

`backend/tests/test_api.py` runs the Streamlit app headlessly and compares its
headline numbers with the API's for the same inputs, and checks that the
constants copied into `api/service.py` (roof albedo ranges, factor labels)
match `app.py`. If an engine change breaks agreement, the test fails.

## Adding something

- **A new input:** add the field to `CalcInput` (`api/schemas.py`), pass it to
  the engine in `api/service.py`, add it to `defaults` in `meta()`, then add the
  control in `frontend/src/components/Sidebar.jsx`.
- **A new result:** compute it in `core/`, return it from `payload()`, draw it
  in the relevant tab component.
- **A new tab:** add a component, add it to `TABS` and the switch in
  `App.jsx`.

## Differences from the Streamlit screen

These are presentation choices; no number differs.

- Rupees use Indian digit grouping (Rs 8,37,237) instead of Rs 837,237.
- The bill scan has an explicit **Scan bill** button; Streamlit scanned as soon
  as a file was chosen. The confirmation check box before the values are used is
  unchanged.
- **Download PDF report** builds and downloads in one step; Streamlit had a
  separate generate and download button.
- Panel result wording: "Bifacial (TOPCon) fits best, a 73% weighted match."
