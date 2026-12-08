# Research Report: Technical/Data Ecosystem
## Solar Sizing Web App for Vadodara (Residential Prosumers, MGVCL Area)

**Project:** Mapping Vadodara's Solar Potential and Community Opportunities
**Scope:** Residential houses only, Vadodara, Gujarat (MGVCL service area)
**Researched:** 6 December 2026
**Overall confidence:** HIGH for irradiance numbers, tariffs, subsidy and library versions; MEDIUM for PR-calibration expectations and OCR performance; LOW for exact Global Solar Atlas PVOUT at Vadodara (look up once on the website).

---

## 0. Headline Recommendations

1. **PSH defaults:** Use NASA POWER monthly GHI climatology (annual **5.41 kWh/m²/day** for Vadodara, verified live during this research), snapshotted into a local CSV. Cross-check once against Global Solar Atlas PVOUT. Never call an API at app runtime.
2. **PSH/PR contract:** Define PSH as *horizontal GHI*. Tilt gain (~5-7%) is then absorbed into the calibrated PR (~0.75). Document this in code or the same number will be double-counted.
3. **Stack:** Python 3.12/3.13, `streamlit 1.68.x`, `pandas 3.1.x` + `numpy 2.x`, `plotly 7.2.x`, `pvlib 0.16.x` (optional), `pdfplumber` + `pytesseract` (Tesseract 5.5) for bills, `reportlab 5.1.x` for PDF. Skip PaddleOCR for MVP.
4. **Architecture:** Pure-Python `core/` package (no Streamlit imports) + thin Streamlit UI. Calibration is an **offline artifact** (`calibration.json`) built by a script from the 20-site survey, not live computation.
5. **Build order:** Sizing engine → degradation → finance → UI → OCR → PDF, with pytest golden tests from day one.
6. **PR starting value:** **0.75** (median expected from the 20-site survey; admissible range 0.65-0.85). The example 7-year-old 3.3 kWp site implies PR ≈ 0.746.

---

## 1. Irradiance & Weather Data for Vadodara

Site: **22.31° N, 73.18° E** (Vadodara).

### 1.1 Verified Vadodara climatology (NASA POWER, 2001-2025)

Fetched live from `power.larc.nasa.gov` during this research (API v2.10.2, MERRA-2/SYN1DEG, climatology 2001-2025):

| Month | GHI (kWh/m²/day = PSH) | T2M (°C) | kWh/kWp @ PR 0.75 |
|-------|----------------------|----------|-------------------|
| Jan | 4.66 | 20.5 | 108 |
| Feb | 5.58 | 23.9 | 117 |
| Mar | 6.58 | 28.5 | 153 |
| Apr | 7.29 | 32.8 | 164 |
| May | 7.51 | 35.0 | 175 |
| Jun | 5.95 | 32.7 | 134 |
| Jul | 4.17 | 28.9 | 97 |
| Aug | 3.93 | 27.4 | 91 |
| Sep | 4.84 | 27.5 | 109 |
| Oct | 5.46 | 26.6 | 127 |
| Nov | 4.70 | 24.1 | 106 |
| Dec | 4.33 | 21.3 | 101 |
| **Annual** | **5.41** | **27.4** | **≈1481** |

The annual value is the `PSH_Vadodara` default: **5.41**. May (7.51) is the peak; August (3.93) is the monsoon trough. The 1481 kWh/kWp/yr figure at PR 0.75 is consistent with the ~1580 kWh/kWp/yr at 80% PR quoted by third-party calculators for Vadodara, and with the 1473 kWh/kWp/yr implied by the surveyed 7-year-old example system. Confidence: HIGH (direct API data).

### 1.2 Source comparison

| Option | What it gives | Access | Resolution | License | Effort | Fit |
|--------|---------------|--------|------------|---------|--------|-----|
| **NASA POWER** | Monthly/daily/hourly GHI, DNI, DHI, temperature, wind; climatology or time series | REST API and CSV, **no key**, `community=RE` | ~1° grid (MERRA-2 / satellite), point-interpolated | Public domain (NASA) | Low | **PRIMARY** for monthly PSH defaults and temperature |
| **Global Solar Atlas** (Solargis / World Bank) | GHI, DNIF, DNI, GTI, PVOUT, optimum tilt maps | Website lookup + GeoTIFF/world downloads; paid API | ~250 m solar layers, ~1 km PVOUT | CC BY 4.0 with attribution | Low | One-time cross-check of PVOUT/GTI and tilt gain |
| **NREL NSRDB** | Half-hourly PSM v3/v4 (GHI/DNI/DHI), 1998-present | Free API key; `pvlib.iotools` clients | 4 km | Open, attribution | Medium | Only if hourly load-matching is added later |
| **NREL PVWatts / SAM** | AC yield estimate with standard loss model (~14% system losses → PR ≈ 0.8) | Web calculator + API key (DEMO_KEY works); SAM desktop | Site | Open tool | Low-Medium | Benchmark annual yield; not a data source |
| **PVGIS** | Hourly/monthly radiation + PV output; `pvlib.get_pvgis_*` | Web + pvlib, no key | ~5-10 km (verify) | Open | Low | Optional backup cross-check; verify India coverage |
| **MNRE / GEDA / NIWE SRRA** | Policy, registration, state ground-station radiation data | Portals / PDFs | Station-level | Varies | Medium | Policy and subsidy facts, not practical irradiance data |
| **MGVCL / GERC** | Tariff schedules, net-metering regulations, consumer bills | PDFs, bill downloads | n/a | Public documents | Low | Finance module constants (see §3.3) |

**Recommendation:** NASA POWER for the shipped PSH table; Global Solar Atlas for a single documented cross-check (record the value and date in the CSV header comment); NSRDB/PVWatts only if the team later adds hourly simulation. The survey's 20 POA readings are a *local calibration check*, not a replacement for climatology: one snapshot per site cannot estimate annual irradiance.

**Methodological note:** If you ever switch PSH from horizontal GHI to plane-of-array (via `pvlib.transposition`), you MUST recalibrate PR, or every estimate will jump ~5-7%. Keep `(PSH_source, PR_source)` as a paired constant in config.

---

## 2. Python Libraries and Fit (versions verified Dec 2026)

| Library | Version | Role | Effort | Fit / Notes |
|---------|---------|------|--------|-------------|
| Python | 3.12 or 3.13 | Runtime | – | All recommended libs require ≥3.11; avoid 3.14 until wheels settle |
| **streamlit** | 1.68.0 | UI | Low | Works well on Windows; `st.cache_data` for the sizing engine; use `st.testing.v1.AppTest` for smoke tests |
| **pandas** | 3.1.2 | Data/survey tables | Low | Requires numpy ≥2.3.3; pandas 3 changed defaults (Copy-on-Write, `str` dtype) — don't copy pre-2026 tutorials |
| **numpy** | 2.x (resolved) | Vector math | Low | Comes with pandas constraints |
| **plotly** | 7.2.0 | Interactive charts | Low | HTML only in Streamlit; for static PDF charts prefer matplotlib (kaleido needs Chrome) |
| **pvlib** | 0.16.1 | Solar position, POA transposition, optional PV modeling | Medium | Pure Python + scipy; use only `solarposition`/`transposition` for the tilt feature; overkill for MVP |
| **matplotlib** | current | Static charts for PDF | Low | Stable on Windows |
| **pdfplumber** | 0.11.x | Extract text from digital MGVCL bill PDFs | Low | MIT license; slow but layout-aware; ideal for text-layer bills |
| **pypdf** | 6.21.x | Merge/split PDFs | Low | BSD; no layout analysis |
| **pytesseract + Tesseract** | Tesseract 5.5.x | OCR for photographed bills | Medium | Needs the Tesseract binary installed separately (UB Mannheim build); set `pytesseract.pytesseract.tesseract_cmd`; add `eng` + `guj` traineddata for bilingual MGVCL bills |
| **PaddleOCR** | 3.7.0 | Best accuracy on photo OCR | High | Heavy (~800 MB+ with PaddlePaddle); as of public benchmarks `pip install paddleocr` pulls paddlepaddle 3.3.1 which fails on CPU (`NotImplementedError`); pin 3.2.2 or disable MKLDNN. **Not recommended for MVP** |
| EasyOCR | 1.7.2 | Alternative OCR | High | Pulls PyTorch; mediocre on receipts in public benchmarks |
| **reportlab** | 5.1.3 | PDF report (Platypus tables, page flow) | Medium | BSD license; best for multi-page tabular reports |
| fpdf2 | 2.9.0 | Simpler PDF alternative | Low | LGPL-3.0; simpler API, weaker tables; fine for a one-page summary |

**Avoid:** PyMuPDF (AGPL-3.0 unless commercially licensed) for anything distributed; `PyPDF2` (dead, merged into pypdf).

### Windows gotchas

- Install Tesseract via the UB Mannheim installer; add its directory to PATH or hardcode `tesseract_cmd`. Test with `pytesseract.get_tesseract_version()`.
- `pyarrow` (Streamlit/pandas dependency) ships Windows wheels; if a wheel is missing, upgrade pip first.
- Microsoft Forms CSV exports are UTF-8 **with BOM** → `pd.read_csv(..., encoding="utf-8-sig")`.
- Keep the project path short and out of OneDrive sync folders (file-lock issues with Streamlit's watcher). `D:\KHOJ Project` is fine.
- `kaleido` (Plotly static export) needs Chrome; avoid it by using matplotlib for the PDF.
- Pin everything in `requirements.txt`; PaddleOCR/PaddlePaddle version skew is the single most common "works on my machine" trap.

---

## 3. Comparable Tools and Differentiation

### 3.1 Landscape

| Tool | Does well | Does poorly | Our differentiation |
|------|-----------|-------------|---------------------|
| **NREL PVWatts** | Fast, credible annual/monthly production estimate; standard loss model | Production only: no bill input, no sizing, no roof area, no subsidy/tariff, no degradation economics; US-centric defaults | End-to-end sizing from the consumer's own bill, local calibration, money saved |
| **NREL SAM** | Full techno-economic simulation, detailed losses | Desktop, complex, overkill for homeowners | Web, one screen, residential-only |
| **Global Solar Atlas calculator** | Authoritative irradiance and PVOUT | No sizing, no roof, no tariff, no finance | Consumer-facing decisions, not resource maps |
| **MNRE National Portal calculator** | Official subsidy logic and vendor flow | Opaque assumptions, generic 3-4 kW recommendation, no roof/shading, no local data | Transparent, auditable formula with Vadodara field data |
| **Vendor calculators** (SolarSquare, Tata, Loom, etc.) | Lead-gen, price quotes, polished | Biased to their product, generic PR, default ~3.3 kW, no degradation/payback detail | Vendor-neutral, measured local data, open assumptions |
| **MGVCL / GEDA** | Bills, net-metering rules, registration | Not an advisory tool | We consume their data and explain it |

### 3.2 Positioning

The app wins on four things competitors don't combine:

1. **Local field data:** 20 measured Vadodara sites with irradiance, roof audits and lifetime meter readings → a calibrated PR, not a generic 0.80.
2. **Exact sizing instead of a default:** S_demand from the actual bill (or OCR), constrained by usable roof area and sanctioned load, with a target-offset slider.
3. **Full economics:** 25-year degradation, GERC slab tariffs, net-metering set-off, PM Surya Ghar subsidy caps, payback and NPV.
4. **A defensible report:** downloadable PDF with assumptions and sources, suitable for a homeowner or a college evaluation.

### 3.3 Policy constants (verified)

- **GERC residential tariff (RGP), effective 1 Apr 2025** (schedule PDF on gercin.org): fixed charges ₹15/25/45/70 per month for ≤2/2-4/4-6/>6 kW; energy charges ₹3.05 (first 50 units), ₹3.50 (next 50), ₹4.15 (next 150), ₹5.20 (>250). Exclusive of electricity duty and FPPAS. A 2026-27 schedule also exists; slab amounts were unchanged per a secondary source (MEDIUM confidence). Store tariffs in YAML with an effective date.
- **Net metering:** GERC (Net Metering Rooftop Solar PV Grid Interactive Systems) Regulations 2016 + Fourth Amendment 2024 (Notification 13 of 2024): residential accounting is on a **billing-cycle** basis; systems above 6 kW attract system-strengthening charges. Surplus export is commonly cited at **₹2.25/unit for the first 5 years** under the SURYA Gujarat agreement (MEDIUM confidence; the agreement text the consumer signs governs).
- **PM Surya Ghar: Muft Bijli Yojana CFA** (MNRE guidelines, verified): **₹30,000/kW for the first 2 kW + ₹18,000 for the 3rd kW, max ₹78,000**; nothing beyond 3 kW. Benchmark cost ₹50,000/kW (first 2 kW), ₹45,000/additional kW. Domestic-content (DCR) modules required. Scheme runs to 31 Mar 2027. No Gujarat state top-up currently announced (MEDIUM).
- **Sanctioned-load cap:** net-metering capacity is tied to the consumer's sanctioned load (GERC regulation cross-reference). The app should warn when `S_final > sanctioned_load_kw`. Exact cap to be verified with MGVCL documentation (LOW-MEDIUM confidence).

---

## 4. Data Pipeline for the 20-Site Survey

### 4.1 Recommended schema

One wide table is fine at n=20, but bills are monthly rows. Use three files:

**`sites.csv`** (one row per site, units suffixed in column names):
```
site_id, survey_date, surveyed_by, address_text, lat, lon, map_link,
sky_weather, system_age_yrs, sanctioned_load_kw, phase,
avg_monthly_units_kwh, roof_usable_area_m2, roof_surface_type, shading_level,
panel_type, panel_brand, panel_model, panel_count, panel_wp,
temp_coeff_pmax_pct_c, soiling_level, tilt_deg, azimuth_deg,
poa_wm2, reflected_wm2, panel_surface_temp_c, ambient_temp_c,
inverter_live_ac_kw, lifetime_kwh,
photo_nameplate, photo_meter, photo_inverter, photo_bill, notes
```

**`bills_monthly.csv`**: `site_id, bill_month (YYYY-MM), units_kwh, bill_amount_inr, billed_demand_kva`

**`calibration.json`** (generated artifact, checked into git):
`psh_monthly, psh_source, pr_median, pr_iqr, pr_ci95, n_used, n_flagged, generated_at, generator_version`

### 4.2 Cleaning & validation rules

| Check | Rule | Action |
|-------|------|--------|
| Encoding | Forms CSV is UTF-8 with BOM | `encoding="utf-8-sig"` |
| Unit strings | Strip `°`, `kW`, `Wp`, `m2`, commas | Regex-parse to float; log every conversion |
| Sentinel | `-999` (NASA convention) or blank | → `NaN` |
| Ranges | tilt 0-35, azimuth 0-360, POA 0-1200 W/m², panel temp -5-90 °C, sanctioned load 0.5-15 kW, roof 10-1000 m², panel_count 1-200 int, panel_wp 100-700 | Reject or flag |
| Cross-field | `panel_count × panel_wp` = system Wp ±5% | Flag |
| Cross-field | `lifetime_kwh / age` vs `avg_monthly_units × 12` ±25% | Flag (meter reset, wrong capacity) |
| Cross-field | `inverter_live_ac_kw ≤ 1.2 × system_kwp` | Flag |
| Cross-field | POA reading vs clear-sky model at timestamp ±30% | Flag (meter aim, clouds) |
| Geo | lat 21.9-22.6 N, lon 72.8-73.5 E | Reject (outside Vadodara) |
| Duplicates | `site_id` unique; near-duplicate lat/lon within 30 m | Human review |
| Outliers | >3× IQR per numeric column | Flag only; never auto-delete |

Keep a `validation_report.csv` listing each flagged row and reason. Never silently drop survey rows: n=20 is small enough that every excluded site must be justified.

### 4.3 Deriving a calibrated performance ratio

Per site (P_dc = panel_count × panel_wp / 1000 in kWp):

**Primary method (energy-based, preferred):**
```
PR_energy = (lifetime_kwh / system_age_yrs) / (P_dc × 365 × PSH_annual)
```
This averages soiling, shading, temperature, inverter and downtime over the system's life.

**Cross-check (snapshot-based):**
```
PR_snap = inverter_live_ac_kw / (P_dc × poa_wm2 / 1000)
PR_snap_temp = PR_snap / (1 + γ × (panel_surface_temp_c - 25)),  γ ≈ -0.0035/°C
```
Use only readings with POA > 400 W/m² and clear sky; a single snapshot is noisy and includes soiling at survey time.

**Worked example (the supplied record):** 10 × 330 Wp = 3.3 kWp, 7 yrs, lifetime 34,026 kWh, POA 708 W/m², panel 36.4 °C, live AC 1.86 kW, 379.25 kWh/month:
- Annual energy = 34,026 / 7 = 4,861 kWh → yield 1,473 kWh/kWp/yr
- **PR_energy = 1,473 / (365 × 5.41) = 0.746**
- PR_snap = 1.86 / (3.3 × 0.708) = 0.796 → temperature-corrected ≈ 0.83
- The ~0.08 gap is consistent with 7 years of degradation (~5%) plus soiling/measurement error; the energy-based value is the one to trust.
- Demand sizing at 100% offset: 4,551 / (365 × 5.41 × 0.75) = **3.07 kWp** (actual roof system 3.3 kWp → the formula is validated by a real Vadodara site).

**Reconciliation rule:** if `|PR_energy - PR_snap_temp| > 0.10`, flag the site for review (soiling, shading, meter reset, wrong Wp).

**Aggregation for the app default:**
1. Use median, not mean (robust at n≈20).
2. Report IQR and a bootstrap 95% CI of the median (10,000 resamples).
3. `PR_default = round(median, 2)`; clamp to [0.65, 0.85].
4. For *new* systems, add +0.02-0.04 (no aging/soiling) but cap at 0.82; expose PR as an advanced input with a range slider.

### 4.4 Handling a small sample honestly

- **Never fit a multi-predictor regression** on n=20. At most compare two strata (e.g., shading level, soiling level) with medians.
- Report `n_used` and `n_flagged` next to every calibrated number: "PR = 0.75 (median of 18 usable sites, IQR 0.71-0.78)".
- With n=20 the CI of the median is roughly ±0.03-0.04 → ±5% on sizing. Show the sizing as a range (e.g., 3.1 kWp [2.9-3.2]) rather than false precision.
- Do **not** estimate degradation from the age-vs-PR cross-section: age is confounded with module quality, soiling and installation year. Use literature (0.5-0.8%/yr; default 0.7%) with a sensitivity slider.
- Keep survey data and calibration script in the repo so a reviewer can reproduce `calibration.json` exactly.

---

## 5. MVP Architecture and Build Order

### 5.1 Module layout

```
solar-vadodara/
├─ app.py                      # Streamlit entry: Sizing | Savings | Bill scan | Report
├─ core/                       # pure functions, no Streamlit, no file I/O
│  ├─ units.py                 # kWp/W/kWh/m2 conversions + enums
│  ├─ irradiance.py            # PSH table lookup, optional pvlib POA
│  ├─ sizing.py                # S_demand, S_roof, S_final with constraints
│  ├─ degradation.py           # E1, Ey, 25-year table
│  └─ finance.py               # GERC slabs, net metering, subsidy, payback, NPV
├─ config/
│  ├─ psh_vadodara_2026.csv     # NASA POWER snapshot + source metadata header
│  ├─ tariff_gerc_2025-26.yaml
│  ├─ subsidies.yaml
│  └─ calibration.json         # generated from survey
├─ io/
│  ├─ schemas.py               # column specs, ranges, sentinels
│  ├─ survey_loader.py         # Forms CSV -> typed df + validation report
│  └─ bill_ocr.py              # pdfplumber text layer -> regex; tesseract fallback
├─ scripts/
│  ├─ build_calibration.py     # survey -> calibration.json (offline, auditable)
│  └─ fetch_psh.py             # one-time NASA POWER snapshot
├─ report/
│  └─ pdf_builder.py           # reportlab Platypus
├─ tests/
│  ├─ fixtures/example_site.json   # the 3.3 kWp record as golden input
│  ├─ test_sizing.py  test_degradation.py  test_finance.py
│  └─ test_validation.py  test_ocr_extraction.py
└─ requirements.txt / requirements-dev.txt
```

**Boundary rule:** `core/` never imports Streamlit, pandas is allowed only at the edges (loader), and every constant lives in `config/` with a source comment. `calibration.json` is built offline; the app only reads it.

### 5.2 Sizing flow

```
bill kWh/yr (manual or OCR) ──► S_demand = kWh × offset / (365 × PSH × PR)
roof_usable_m2 ──────────────► S_roof  = area / m2_per_kWp   (6.5-7.5 modern; ~8 for 330 Wp)
sanctioned_load_kw ─────────► cap + warning
                    └────────► S_final = min(S_demand, S_roof, cap)
S_final ──► degradation ──► finance ──► charts ──► PDF
```

### 5.3 Build order

| # | Milestone | Deliverable | Exit criteria | Est. |
|---|-----------|-------------|---------------|------|
| 1 | Sizing engine | `core/sizing.py`, `units.py`, tests | Golden record: 379.25 kWh/mo, PR 0.75 → S_demand = 3.07 kWp ±0.02; roof cap test | Week 1-2 |
| 2 | Degradation | `core/degradation.py` | E1 = S × PSH × 365 × PR; Ey strictly decreasing for d > 0 | Week 2 |
| 3 | Finance | `core/finance.py` + tariff YAML | Slab boundary tests at 50/100/250 units; subsidy at 1.5/2.5/3/6 kW = ₹45k/₹69k/₹78k/₹78k | Week 3 |
| 4 | Streamlit UI | App pages + Plotly charts | A homeowner can go from bill input to savings chart without touching code | Week 4-5 |
| 5 | OCR bill scan | `io/bill_ocr.py` + editable fields | Digital MGVCL PDF extracts units/load; photo path always falls back to manual entry | Week 6 |
| 6 | PDF report | `report/pdf_builder.py` | One command exports a 2-page report with assumptions, sources and charts | Week 7 |
| 7 | Polish | Validation report page, error states, demo script | Demo runs end-to-end on 3 fixtures | Week 8 |

**If time runs out, cut in this order:** OCR → PDF (use browser print) → pvlib tilt optimization.

### 5.4 Test strategy

- **Golden tests:** the supplied 3.3 kWp record is the canonical fixture (sizing, PR, yield). Freeze its expected outputs.
- **Property tests (`hypothesis`):** S_demand increases with annual kWh and offset; decreases with PR and PSH; S_final never exceeds S_roof.
- **Boundary tests:** tariff slabs at exactly 50/100/250 units; subsidy at exactly 2 and 3 kWp; leap-year days; zero roof area.
- **Validation tests:** synthetic rows for each rule in §4.2 (bad tilt, wrong unit string, duplicate site).
- **OCR tests:** 3 real text-layer MGVCL PDFs with expected fields; mark photo-bill tests `xfail`. OCR must never be on the critical path: the form fields are always editable.
- **UI smoke:** `streamlit.testing.v1.AppTest` on the main page.

### 5.5 Setup commands (Windows)

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
Install Tesseract separately (UB Mannheim build) and verify with `pytesseract.get_tesseract_version()`.

---

## 6. Top Risks

| # | Risk | Likelihood | Impact | Mitigation |
|---|------|-----------|--------|------------|
| 1 | OCR fails on photographed/bilingual (Gujarati) MGVCL bills | High | Medium | pdfplumber first for digital PDFs; OCR is a convenience with editable fields and regex+arithmetic validation (units × tariff ≈ bill amount); manual entry always available |
| 2 | n=20 overfits the PR default | Medium | High | Median + bootstrap CI; clamp to [0.65, 0.85]; show sizing as a range; never regress on 20 points |
| 3 | PSH/PR double counting (tilt gain counted twice) | Medium | High | Define PSH = horizontal GHI in code and docs; pair constants; recalibrate on any PSH change |
| 4 | Policy drift (tariffs, subsidy, surplus rate) | High | Medium | All constants in dated YAML; show "as of" dates in the UI and PDF; never hardcode rupees in functions |
| 5 | Windows dependency pain (Tesseract binary, PaddleOCR/paddlepaddle skew, kaleido) | High | Low-Med | Pin versions; avoid PaddleOCR and kaleido in MVP; document install steps in README |
| 6 | Scope creep (auth, database, multi-city) | Medium | High | Local CSV/SQLite only; residential-only; Vadodara-only for the MVP |
| 7 | Dirty Microsoft Forms export (units embedded in strings, blanks, duplicates) | High | Medium | Schema + validation report (§4.2); human review of flags |
| 8 | Snapshot live-AC reading misread as STC power (low POA, temp, clipping) | High | Low | Use it only as a cross-check, never for sizing; require POA > 400 W/m² |
| 9 | Unit errors (Wp vs kWp, units = kWh, daily vs annual PSH) | Medium | High | Units in every column/function name; golden tests; a single `units.py` |
| 10 | Over-promising savings (net-metering surplus at ₹2.25 vs slab offset) | Medium | Medium | Model self-consumption first (slab value), surplus second; show both cases |

---

## 7. Open Questions

1. Exact Global Solar Atlas PVOUT/GTI for Vadodara: read once from globalsolaratlas.info and record with date (expected ~1500-1650 kWh/kWp/yr; LOW confidence).
2. GERC sanctioned-load cap and current surplus-export rate for a plant commissioned in 2026: verify in the signed net-metering agreement/regulation text.
3. PVGIS India coverage: verify before offering it as an alternative source.
4. Gujarati OCR quality on real MGVCL bills: test with `guj` traineddata on 3 real photos before committing to OCR scope.

---

## 8. Sources

| Source | Used for | Confidence |
|--------|----------|------------|
| NASA POWER API v2.10.2, climatology 2001-2025 (fetched 6 Dec 2026) | Vadodara GHI/DNI/temperature; PSH 5.41 | HIGH |
| Global Solar Atlas / World Bank data catalog (globalsolaratlas.info) | Source capabilities, CC BY 4.0, resolutions | HIGH (exact Vadodara PVOUT not fetched) |
| GERC tariff schedule w.e.f. 1 Apr 2025 (gercin.org PDF) | Residential slabs and fixed charges | HIGH |
| GERC Net Metering Rooftop Solar (Fourth Amendment) Regulations 2024, Notification 13/2024 (mgvcl.com) | Net-metering structure, billing-cycle accounting, 6 kW strengthening | HIGH |
| MNRE PM Surya Ghar CFA Guidelines (mnre.gov.in, July 2025 PDF) | Subsidy structure, benchmark costs, DCR, scheme period | HIGH |
| pvlib releases (github.com/pvlib/pvlib-python; PyPI) | pvlib 0.16.1, Python ≥3.11 | HIGH |
| Streamlit release notes (docs.streamlit.io) | streamlit 1.68.0 | HIGH |
| Plotly changelog (github.com/plotly/plotly.py) | plotly 7.2.0 | HIGH |
| pandas release notes (pandas.pydata.org) | pandas 3.1.2, numpy ≥2.3.3 | HIGH |
| ReportLab / fpdf2 on PyPI | reportlab 5.1.3, fpdf2 2.9.0 | HIGH |
| pdfplumber compare page (pdfplumber.dev) | pdfplumber 0.11.11, pypdf 6.21.4, licenses | HIGH |
| Public OCR benchmarks (prometheus-maker notes; ocrrouter.ai, Nov 2026) | Tesseract vs PaddleOCR trade-offs, paddlepaddle CPU install bug | MEDIUM |
| quickestimate.co / uvrgreenenergies.com MGVCL net-metering guides | ₹2.25 surplus rate, billing set-off | MEDIUM (secondary sources; agreement governs) |
