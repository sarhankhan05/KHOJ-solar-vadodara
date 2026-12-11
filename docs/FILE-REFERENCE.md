# File reference

> **Layout note:** the Python code now lives in `backend/` (`core/`, `billing/`, `survey/`, `report/`, `config/`, `scripts/`, `tests/`, `app.py`) and the React app in `frontend/`. Paths below are relative to `backend/` unless stated. The JSON API in `backend/api/` is described in [`REACT-FRONTEND.md`](REACT-FRONTEND.md).

What every file in the repository does. Grouped by folder.

## Root

| File | Purpose |
|---|---|
| `app.py` | Streamlit entry point. Renders the sidebar inputs, the bill-scan confirmation gate, the three-answer summary and the five tabs. Contains no physics or financial formulas - it calls `core/`. |
| `requirements.txt` | Runtime and test dependencies for the Streamlit backend. |
| `requirements-api.txt` | Extends `requirements.txt` with FastAPI, Uvicorn, python-multipart, and pypdfium2 for the React frontend API & PDF rendering. |
| `README.md` | What the project is, quick start, usage, structure, docs index. |
| `LICENSE` | MIT license. |
| `CONTRIBUTING.md` | Setup, workflow, code rules and review process. |
| `CODE_OF_CONDUCT.md` | Team behaviour expectations. |
| `SECURITY.md` | How bill/survey privacy is handled and how to report a problem. |
| `.gitignore` | Excludes `.venv/`, `node_modules/`, `.env*`, native Capacitor build folders (`frontend/android/`, `frontend/ios/`), private bills/survey workbooks, Tesseract data and caches. |
| `.streamlit/config.toml` | Theme palette and disabled usage telemetry. |

## `.github/`

| File | Purpose |
|---|---|
| `pull_request_template.md` | PR checklist (tests, private data, docs, reviewer). |
| `ISSUE_TEMPLATE/bug_report.md` | Structured bug report. |
| `ISSUE_TEMPLATE/feature_request.md` | Structured feature request. |

## `core/` - pure Python engines

No Streamlit, no pandas, no file or network access.

| File | Purpose |
|---|---|
| `__init__.py` | Marks the package and states the purity rule. |
| `units.py` | Unit conventions and conversions (Wp↔kWp, kWh/m²/day↔PSH, monthly→annual). |
| `irradiance.py` | Vadodara monthly PSH from the NASA POWER 2001-2025 snapshot, annual average and monthly generation shares. |
| `sizing.py` | `SizingInput`/`SizingResult` and `size_system`: `S_demand` (F2), `S_roof` (F3), specific yield (F1), flags for roof/sanctioned load/subsidy cap. |
| `degradation.py` | Technology presets, first-year loss (F4), compounding year energy (F5), closed-form lifetime total (F6), retention (F7), scenario fan. |
| `tariff.py` | GERC FY2026-27 slabs (F8), fixed charges (F9), FPPPA (F10), duty (F11), marginal rate, tariff escalation. |
| `finance.py` | PM Surya Ghar subsidy (F18), monthly net metering (F12), annual savings (F13), payback (F14), NPV (F15), IRR (F16), LCOE (F17), 25-year cash flow with inverter replacement. |
| `load_shift.py` | Appliance library, shiftable energy (F19-F20), seasonal export estimate (F21), avoided export (F22), value (F23), bill reduction (F24). |
| `day_model.py` | Load shifting guide (F39-F41): sun shape, clear/cloudy mix, home demand shape, in 30-minute slots. Pure Python. |
| `appliance_catalog.py` | Seven shiftable appliances with three sizes each, habitual times, windows, loss factors and availability rules. |
| `shift_planner.py` | Guide engine (F42-F52): best start per appliance, self-consumption, value under net billing and net metering, willingness sweep. |
| `shift_guide.py` | Turns the plan into prioritised recommendations, suggestions, assumptions and cited sources. |
| `load_profile.py` | Hour-by-hour load-shifting plan (F34-F38): 6 AM-6 PM demand and solar shapes, placement of the picked appliances into sunny hours, per-appliance best run window, self-consumption before and after. Energy and timing only; additive, nothing else imports it except `api/service.py`. |
| `recommend.py` | Panel option library and weighted scoring matrix (F29) with per-factor scores and weakest factor. |
| `design.py` | Panel-count options (F30), inverter sizing (F31), best-value offset sweep (F32) and the practical advice checklist (F33). |

## `api/` - FastAPI layer for the React frontend

| File | Purpose |
|---|---|
| `__init__.py` | Package marker. |
| `main.py` | FastAPI app with `/api/health`, `/api/meta`, `/api/calculate`, `/api/report`, `/api/load-profile`, `/api/load-profile.xlsx`, `/api/shift/catalog`, `/api/shift/guide`, `/api/shift/guide.xlsx`, `/api/bill/status`, `/api/bill/scan`, CORS middleware, and static `frontend/dist/` serving. |
| `schemas.py` | Pydantic request/response models mirroring sidebar/mobile inputs and engine outputs. |
| `service.py` | Orchestrates `core/`, `billing/`, and `report/` with no duplicated physics/financial math. |

## `billing/` - MGVCL bill ingestion

| File | Purpose |
|---|---|
| `__init__.py` | Package marker; explains why it is not called `io`. |
| `schemas.py` | Pydantic `MGVCLBill` model, `FieldEvidence`, `ValidationIssue`, `ParsedBill`, confidence formula and bands. |
| `validation.py` | Range checks, fixed-charge vs load band, component-sum vs total, average-rate sanity, solar net-units warning. |
| `bill_parser.py` | Label-anchored parser for printed Gujarati spot bills, printed consumption detail, and portal e-bills (`Reading Difference` fallback, Gujarati/English labels, billing-month normalisation, bi-monthly billing-period detection, per-field evidence). |
| `bill_ocr.py` | PDF text extraction (`pdfplumber`) with `pypdfium2` image-render fallback for scanned PDFs, Tesseract discovery, EXIF-aware image loading, deskew, gridline removal, `eng+guj` OCR passes, multi-read merge across preprocessing/PSM variants. |
| `bill_reader.py` | Multi-read OCR voting pipeline: runs preprocessing/PSM passes lazily until two reads agree, repairs OCR typos, takes a zoomed second look at `H.P/K.W`, and flags disagreements. |

## `survey/` - Phase 1 field data

| File | Purpose |
|---|---|
| `__init__.py` | Package marker. |
| `loader.py` | Column mapping, typed `SiteRecord`, range and cross-field validation, `SurveyIssue` report, workbook reader. |
| `calibration.py` | Per-site PR from lifetime energy (F25) and from the snapshot (F26-F27), bootstrap CI, calibrated default (F28), artifact load/write helpers. |

## `report/`

| File | Purpose |
|---|---|
| `__init__.py` | Package marker. |
| `profile_xlsx.py` | `build_profile_xlsx`: Excel export (Summary, Hourly, Schedule) of the hour-by-hour load-shifting plan. |
| `pdf_builder.py` | `ReportData` and `build_report_pdf`: inputs, sizing, matplotlib degradation chart, economics, year table, sources, footer. |

## `config/`

| File | Purpose |
|---|---|
| `calibration.json` | Generated artifact: PR median/IQR/CI/default, per-site metrics and flags from the 23-site survey. Contains no personal data. |

## `scripts/` - developer utilities

| File | Purpose |
|---|---|
| `demo.py` | Runs sizing, degradation and economics on the surveyed 3.3 kWp record. |
| `build_calibration.py` | Reads the survey workbook and rewrites `config/calibration.json`. |
| `inspect_bills.py` | Dev check over a folder of real bills; prints parsed fields and confidence only. |
| `inspect_survey.py` | Dev check over the survey workbook: columns, types, samples. |
| `setup_tessdata.py` | Copies English/OSD models and downloads Gujarati into the local `tessdata/`. |
| `eval_ocr.py` | Evaluates OCR + parser accuracy on synthetic MGVCL bill images degraded like phone photos (tilt, shadow, blur, JPEG). |
| `ui_research.py` | Runs the ui-ux-pro-max searches used for the UI review; needs that skill installed. |

## `tests/` - unittest suite

| File | Covers |
|---|---|
| `test_api.py` | FastAPI endpoints, parity with Streamlit calculations, bill upload & report generation, CORS/validation. |
| `test_app.py` | Headless Streamlit smoke tests (renders, slider changes the recommendation). |
| `test_bill_parser.py` | Printed spot bills, portal e-bills, `Reading Difference` fallback, month formats, missing/misread fields, fixed-charge mismatch, component sum. |
| `test_bill_ocr.py` | PDF round-trip, preprocessing, real Tesseract read of a generated bill image, dependency error path. |
| `test_bill_reader.py` | Unified bill reader pipeline across digital PDFs, scanned PDFs, camera photos, and pasted text. |
| `test_sizing.py` | Irradiance annual value, specific yield, golden 3.3 kWp record, roof cap, flags, invalid inputs. |
| `test_degradation.py` | First-year formula, compounding, closed-form sum, monotonicity, retention, scenario ordering, presets. |
| `test_tariff.py` | Slab boundaries 50/100/250, fixed-charge bands, full bill breakdown, marginal rate, escalation. |
| `test_finance.py` | Subsidy tiers, monthly netting cases, payback interpolation, NPV, IRR, inverter replacement, escalation/export sensitivity. |
| `test_shift_guide.py` | Load shifting guide: day model, catalogue, planner invariants, advice rules, API, workbook. |
| `test_load_profile.py` | Hourly plan: shapes normalised, energy conserved, only window hours used, never above headroom, self-consumption rises, unplaced energy reported, validation; API: month changes output, money matches `load_shift`, `/api/calculate` unchanged, Excel export. |
| `test_revenue.py` | Positive offset: default 100 % cap kept, `allow_surplus` sizing and ceiling, roof still limits, API needs `sell_surplus`, advice/sweep change, PDF, normal numbers unchanged, six roof surfaces. |
| `test_load_shift.py` | Appliance energy, seasonal export, ToU-only value, export arbitrage, bill %, validation. |
| `test_recommend.py` | Weight sum, ranking, technology-specific scores, shading/albedo effects, roof constraint, invalid inputs. |
| `test_design.py` | Panel counts and roof fit, inverter sizing, offset sweep, advice rules. |
| `test_survey.py` | Forms cell parsing, geofence, duplicates, PR metrics, calibration median/CI/default, no-usable-sites error. |
| `test_pdf_report.py` | PDF is produced, contains the key sections, builds when payback never happens. |

## `frontend/` - React app (Vite + Capacitor)

| File / Folder | Purpose |
|---|---|
| `package.json`, `vite.config.js` | Vite build scripts (`dev`, `build`, `check:i18n`) and `/api` dev proxy to `localhost:8000`. |
| `capacitor.config.json`, `.env.example` | Capacitor Android/iOS wrapper config and optional `VITE_API_BASE` template. |
| `scripts/check-i18n.mjs`, `make_splash_image.py` | i18n key-parity validator (`en`, `hi`, `gu`) and splash asset helper. |
| `src/main.jsx`, `src/api.js`, `src/useCalculation.js`, `src/format.js` | Entry switcher (`/` SolarScope vs `?view=classic`), backend HTTP client, calculation hook, number formatters. |
| `src/app/` | SolarScope mobile-first UI: `screens/` (`Splash`, `Onboarding`, `Main`), `tabs/` (`Home`, `Money`, `Panels`, `Tips`, `Me`), `components/` (`BillScan`, `HourlyPlan`, `shift/` (the guide and its charts), `ui`), `art/`, `i18n/` (`en`, `hi`, `gu`), `store.jsx`, `storage.js`, `speech.js`, `native.js`. |
| `src/classic/` | Classic desktop sidebar layout (`ClassicApp.jsx`, `components/`, `styles.css`). |

## `docs/`

| File | Purpose |
|---|---|
| `FORMULAS.md` | Formula register F1-F29 with sources and code locations, plus degradation evidence. |
| `ARCHITECTURE.md` | Layers, request lifecycle, design decisions, extension points, limits. |
| `FILE-REFERENCE.md` | This file. |
| `REACT-FRONTEND.md` | React architecture, API contract, and how to extend endpoints/views. |
| `MOBILE-APP.md` | SolarScope setup wizard, tabs, bill OCR/PDF pipeline, i18n, and Capacitor steps. |
| `CALCULATIONS.md` | Narrative explanation of every model with worked examples. |
| `DATA-AND-PRIVACY.md` | Survey fields, bill formats, what is committed, privacy rules. |
| `TESTING.md` | How to run and extend the test suite. |
| `UI-DESIGN.md` | Audience, structure, plain-language rules, palette, accessibility. |

## `research/`

The research reports that the model is based on (irradiance, tariffs, degradation
literature, OCR stack, panel recommendation, consolidated plan). Copied from the
project's research phase so documentation references resolve in the repo.

## Not in the repository

| Item | Why |
|---|---|
| `Bills/` (47 customer bills) | Personal data - never commit |
| `Final_Khoj236 Solar Field Work Survey Data.xlsx` | Contains team emails and site details |
| `.venv/` | Machine-specific virtual environment |
| `tessdata/` | Large traineddata files; regenerate with `scripts/setup_tessdata.py` |
| `energies-16-03706.pdf` | Reference paper; cite the DOI instead of committing the PDF |
