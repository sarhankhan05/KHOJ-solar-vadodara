# Vadodara Solar Sizer

A data-driven rooftop solar sizing web app for residential prosumers in
Vadodara, Gujarat (MGVCL service area).

Instead of the usual generic 3.3 kW recommendation, it sizes a system from
**your** bill, **your** roof and **your** target offset - then shows what it
costs, when it pays back, and how long the panels will realistically last.

Built by **KHOJ 236 Team** with a Python engine and API (FastAPI) and a React
frontend. The original Streamlit app is kept in `backend/app.py`.

---

## What it does

| Feature | Detail |
|---|---|
| **Exact sizing** | `S_demand` from annual units + target offset, `S_roof` from shadow-free area, and the subsidy-optimal size - shown side by side |
| **Field-calibrated performance ratio** | PR = 0.70 default, calibrated from 23 surveyed Vadodara rooftops (median 0.669) |
| **25-year yield forecast** | First-year LID + compounding annual degradation, optimistic/base/conservative bands, warranty floor |
| **Real MGVCL economics** | GERC telescopic slabs, FPPPA + duty, PM Surya Ghar subsidy, billing-cycle net metering, surplus at Rs 2.25 |
| **Payback & ROI** | Payback year, NPV, IRR, LCOE, cumulative cash position, inverter replacement |
| **Panel technology advice** | Explainable weighted matrix for Poly / Mono PERC / TOPCon / HJT / Bifacial |
| **Hardware recommendations** | Panel count for 540-590 Wp modules, inverter size, and the best-value target offset |
| **Load shifting** | Value of moving appliances into solar hours, honestly priced under net metering, plus an hour-by-hour plan of when to run each appliance (Excel download) |
| **Load shifting guide** | Pick appliances, sizes and routine; get a start time per appliance, advice, charts (day, sun map, timeline, year, money) and an Excel workbook, with value shown for today's net metering and for hourly net billing |
| **Positive offset** | Optional goal to size above 100 % and sell the extra units to MGVCL; sizing, payback, best-value sweep, advice and the PDF all adapt |
| **Bill scanner** | Digital MGVCL PDFs (text + page render fallback via pypdfium2), portal e-bills, pasted text; printed/Gujarati spot bill & photo OCR via Tesseract |
| **PDF report** | Two-page downloadable summary with assumptions and sources |

The lifetime question is answered in three parts: **25-year warranty**,
**25-30+ years expected module life**, **10-15 years inverter life** - with a
Vadodara-specific table of what actually shortens panel life (heat, dust,
monsoon humidity, shading, install quality).

---

## Quick start

**Requirements:** Python 3.10 or newer and Node.js 18 or newer. Tesseract is
optional (only for photo bills).

The project is split in two folders:

| Folder | What it is |
|---|---|
| `backend/` | The Python engines (`core/`, `billing/`, `survey/`, `report/`), the JSON API (`api/`), the original Streamlit app (`app.py`), tests and scripts |
| `frontend/` | The React app (Vite). It only shows data and sends inputs; every number comes from the backend |

```bash
git clone <your-repo-url>
cd solar-vadodara
```

### 1. Start the backend (terminal 1)

```bash
cd backend
python -m venv .venv
```

Windows: `.venv\Scripts\activate`  
macOS / Linux: `source .venv/bin/activate`

```bash
pip install -r requirements-api.txt
uvicorn api.main:app --reload --port 8000
```

The API docs open at <http://localhost:8000/docs>.

### 2. Start the React frontend (terminal 2)

```bash
cd frontend
npm install
npm run dev
```

The app opens at <http://localhost:5173>. Vite forwards `/api` requests to the
backend on port 8000.

### One-process mode (no Node needed at run time)

```bash
cd frontend && npm install && npm run build
cd ../backend && uvicorn api.main:app --host 0.0.0.0 --port 8000
```

The backend serves the built React app at <http://localhost:8000> (and to phones on
the same Wi-Fi via `http://<your-pc-ip>:8000`).

### The original Streamlit app

Still available and unchanged:

```bash
cd backend
pip install -r requirements.txt
streamlit run app.py
```

### Run the tests

```bash
cd backend
python -m unittest discover -s tests -v
```

Expected: 180 tests run with 0 failures (`test_api.py` also verifies that the API
returns the same numbers as the Streamlit app for the same inputs; 4 OCR-stack
tests skip depending on whether Tesseract is on `PATH`). For the frontend:

```bash
cd frontend
npm run check:i18n
npm run build
```

---

## Optional: photo-bill OCR

Digital PDFs and pasted text work without this. For photographed bills you
need the Tesseract binary and the Python wrapper (already in
`requirements.txt`):

| OS | Install |
|---|---|
| Windows | `winget install UB-Mannheim.TesseractOCR` (or the installer from the [UB Mannheim builds](https://github.com/UB-Mannheim/tesseract/wiki)) |
| macOS | `brew install tesseract` |
| Ubuntu/Debian | `sudo apt install tesseract-ocr` |

Then create the project-local language data (English, OSD, Gujarati):

```bash
cd backend
python scripts/setup_tessdata.py
```

The app finds Tesseract even when it is not on `PATH`.

---

## Optional: rebuild the calibration

`backend/config/calibration.json` is already committed, so the app works out of the
box. To rebuild it you need the Phase 1 survey workbook (not in this repo -
it contains team and customer data). Put the `.xlsx` in the project root (the
folder that contains `backend/` and `frontend/`) and run:

```bash
cd backend
python scripts/build_calibration.py
```

It prints the per-site PR table and rewrites `config/calibration.json`.

---

## Using the app

Opening <http://localhost:8000> (or <http://localhost:5173> in dev mode) launches
**SolarScope**, the mobile-first experience in English, Hindi, or Gujarati:

1. **Setup wizard** - enter monthly units and sanctioned load (manually or via
   the **Upload bill** modal supporting photos, PDFs, or pasted e-bill text),
   roof size (each option shows its range), roof material (six options
   including *Others*), and the goal: remove part of the bill, or **earn from
   extra power** by selling surplus units to MGVCL.
2. **Home** - recommended kWp capacity, 25-year degradation band, roof fit,
   system/tariff assumptions, and PDF report download.
3. **Money** - PM Surya Ghar subsidy, net cost, payback, 25-year NPV offset curve,
   bill reduction, and financing/advanced options.
4. **Panels** - Mono PERC, TOPCon, and Bifacial comparison with wattage presets
   (540 / 545 / 550 Wp) and per-factor scores.
5. **Tips** - daytime appliance shifting savings with live share sliders, an
   hour-by-hour plan of when to run each appliance (whole year, summer,
   monsoon or winter, with Excel download), and the next-step checklist.
6. **Me** - saved profile editor, language switcher, PDF report export, and bill
   re-upload.

You can switch to the full-page **Classic** desktop layout at any time by
appending `?view=classic` to the URL (or running `streamlit run app.py`), which
presents the sidebar inputs, three-answer summary, and five desktop tabs
(**System size**, **Money & payback**, **Panel choice**, **Load shifting**, and
**Report**).

---

## Project structure

```
solar-vadodara/
├─ backend/
│  ├─ api/                FastAPI layer for the React app (calls the engines, no formulas)
│  ├─ app.py              original Streamlit UI (kept)
│  ├─ core/               pure-Python engines (no UI, no pandas)
│  │  ├─ units.py            unit conventions
│  │  ├─ irradiance.py       Vadodara monthly PSH (NASA POWER)
│  │  ├─ sizing.py           S_demand, S_roof, S_final
│  │  ├─ degradation.py      25-year yield and scenarios
│  │  ├─ tariff.py           GERC slabs, fixed charges, FPPPA, duty
│  │  ├─ finance.py          subsidy, net metering, payback, NPV, IRR, LCOE
│  │  ├─ load_shift.py       appliance shifting value
│  │  ├─ load_profile.py     hour-by-hour load-shifting plan
│  │  ├─ day_model.py / appliance_catalog.py / shift_planner.py / shift_guide.py
│  │                        load shifting guide (see docs/LOAD-SHIFTING.md)
│  │  ├─ recommend.py        panel technology matrix
│  │  └─ design.py           panel count, inverter, best-value offset, advice
│  ├─ billing/            MGVCL bill ingestion (schema, validation, parser, OCR)
│  ├─ survey/             Phase 1 survey loader and PR calibration
│  ├─ report/             PDF report builder
│  ├─ config/             generated calibration artifact
│  ├─ scripts/            calibration, inspection and setup utilities
│  ├─ tests/              unittest suite (engines, API, Streamlit smoke tests)
│  ├─ requirements.txt        original dependencies
│  └─ requirements-api.txt    + FastAPI, uvicorn (for the React app)
├─ frontend/              React app (Vite + Capacitor)
│  ├─ scripts/            build splash art & i18n parity check (`check-i18n.mjs`)
│  └─ src/
│     ├─ app/             SolarScope mobile-first app (screens, tabs, i18n, art)
│     └─ classic/         desktop sidebar view (`?view=classic`)
├─ docs/                  full documentation
└─ research/              research reports behind the model
```

A file-by-file explanation is in
[`docs/FILE-REFERENCE.md`](docs/FILE-REFERENCE.md). How the React app and the API
fit together is in [`docs/REACT-FRONTEND.md`](docs/REACT-FRONTEND.md).

---

## Documentation

| Document | What it covers |
|---|---|
| [`docs/REACT-FRONTEND.md`](docs/REACT-FRONTEND.md) | React app, JSON API endpoints, how to extend them |
| [`docs/MOBILE-APP.md`](docs/MOBILE-APP.md) | SolarScope phone-first app, setup flow, Capacitor build steps |
| [`docs/LOAD-SHIFTING.md`](docs/LOAD-SHIFTING.md) | The load shifting guide: research, billing finding, model F39-F52, API, screens, sources |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Layers, data flow, design decisions |
| [`docs/FILE-REFERENCE.md`](docs/FILE-REFERENCE.md) | What every file does |
| [`docs/CALCULATIONS.md`](docs/CALCULATIONS.md) | How everything is calculated, with worked examples |
| [`docs/FORMULAS.md`](docs/FORMULAS.md) | Formula register (F1-F38) with sources |
| [`docs/DATA-AND-PRIVACY.md`](docs/DATA-AND-PRIVACY.md) | Survey fields, bill formats, privacy rules |
| [`docs/TESTING.md`](docs/TESTING.md) | Test layout and how to add tests |
| [`docs/UI-DESIGN.md`](docs/UI-DESIGN.md) | Why the interface looks and reads the way it does |

---

## Data & privacy

Electricity bills and the survey workbook contain personal data and are
**not** in this repository. The app processes bills locally, in memory, with
no cloud OCR and no telemetry. Only the aggregated calibration artifact
(`backend/config/calibration.json`, with anonymous site IDs) is committed.

See [`docs/DATA-AND-PRIVACY.md`](docs/DATA-AND-PRIVACY.md) and
[`SECURITY.md`](SECURITY.md).

---

## Tech stack

- **Python 3.10+**, FastAPI + uvicorn (API), Streamlit (original UI, kept)
- **React 18**, Vite, Recharts (frontend)
- pandas / numpy / openpyxl (survey ingestion)
- Pydantic v2 (bill schema)
- pdfplumber (PDF bills), OpenCV + Pillow + pytesseract/Tesseract (photo OCR)
- reportlab + matplotlib (PDF report)
- `unittest` (no extra test dependency)

---

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). In short: branch, keep changes
focused, add tests, never commit private data, open a PR.

---

## License

[MIT](LICENSE)

## Disclaimer

This tool gives **estimates**, not financial advice, and it is not a substitute
for a site survey by a licensed installer. Payback depends on tariffs,
self-consumption, subsidy availability and weather. A grid-tied inverter does
not provide backup power during outages unless a battery is installed.
