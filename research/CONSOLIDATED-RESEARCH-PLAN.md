# Consolidated Research & Build Plan
## Vadodara Residential Solar Sizing App

Date: 6 December 2026
Scope: residential houses only, MGVCL service area, Vadodara, Gujarat.

Source reports (this folder):
- `domain-researcher/vadodara-residential-solar-domain-research.md`
- `project-researcher/RESEARCH.md`
- `advisor-researcher/` (panel lifetime modelling comparison)
- `ai-researcher/OCR_AND_RECOMMENDATION_RESEARCH.md`

---

## 1. Decisions at a glance

| Topic | Decision |
|---|---|
| Sizing | Keep `S_demand = Annual kWh x Offset / (365 x PSH x PR)` and `S_roof = area / m2_per_kWp`; add subsidy-optimum size; default offset 80-90% |
| PSH / PR | Ship NASA POWER monthly GHI (annual **5.41 kWh/m2/day**, horizontal); PR default **0.76**; keep them a paired constant |
| Degradation | Warranty presets by technology + Vadodara climate adjustment (base 0.60%/yr) + P10/P90 bands; never a "measured" rate from snapshots |
| Lifetime | Module: 25-yr warranty, 25-30+ expected; inverter: 10-15 yrs, replace ~year 12; separate from module life |
| Finance | Monthly net-metering loop, slab-wise marginal tariff, surplus at Rs 2.25, subsidy, O&M, inverter replacement, payback as a range |
| Load shifting | Compute from appliance shifts; do not hardcode 22%; note that monthly net metering limits its value |
| OCR | Tesseract 5 + OpenCV preprocessing (eng + guj), pdfplumber for digital PDFs, Pydantic validation, mandatory user confirmation |
| Recommendation | Weighted scoring matrix, explainable; no ML on 20 samples |
| Architecture | Pure-Python `core/` + thin Streamlit UI; `calibration.json` built offline by a script |
| Build order | Sizing -> degradation -> finance -> UI -> OCR -> PDF (~8 weeks) |

---

## 2. Reconciled Vadodara constants

Two reports differ slightly; both are within uncertainty.

| Constant | Value | Source / note |
|---|---|---|
| GHI (horizontal) | **5.41 kWh/m2/day** shipped; 5.55 IMD cross-check | NASA POWER 2001-2025 live fetch vs IMD Baroda. Difference ~2.5%, inside uncertainty |
| PSH at 12-15 deg tilt | ~5.6-5.7 | Tilt gain ~5%; absorbed into PR by contract |
| Optimum tilt | ~27 deg south | PVGIS; latitude rule gives 22 deg |
| PR default | **0.76** (range 0.72-0.80) | Design PR Gujarat 0.75-0.80; example 7-yr site implies 0.746 |
| Specific yield | **~1,500 kWh/kWp/yr** central; benchmark range 1,450-1,720 | 5.41 x 365 x 0.76 = 1,501; example record 1,473; Global Solar Atlas 1,701 at optimum |
| Monsoon shape | August ~3.93 PSH vs May ~7.51 | NASA POWER monthly table |
| Cell temp rise | +25 to +35 C over ambient | Vadodara May max 40.9 C |
| Temp coefficient | from datasheet: PERC ~-0.42, TOPCon ~-0.29, HJT ~-0.26 %/C | Field form records this |
| Soiling (dry season) | **0.37 +/- 0.09%/day** | IIT Gandhinagar study; monthly cleaning 2.5-4%/yr, quarterly 6-9%, never 12-18%+ |
| Roof albedo | concrete 0.20-0.35, terracotta 0.25-0.40, china mosaic 0.35-0.55, white cool roof 0.65-0.88 | Gates bifacial gain only |
| Bifacial gain | default **0%**; +2-4% flush on white roof; never >8% without measured rear irradiance | Geometry-dependent |
| Area per kWp | 6.5-7.5 m2 (modern high-Wp modules ~6.5; 330 Wp ~8) | Derive from module dimensions when known |

**PSH/PR contract:** define PSH as horizontal GHI in code and docs. If anyone switches to plane-of-array PSH, PR must be recalibrated at the same time or every estimate jumps ~5-7%.

---

## 3. Sizing engine

```
S_demand  = Annual kWh x Target Offset / (365 x PSH x PR)
S_roof    = Shadow-free roof area / m2_per_kWp
S_subsidy = 3.0 kWp (central cap) or 2.18 kWp (state top-up, if confirmed)
S_final   = min(S_demand, S_roof)   # sanctioned load shown, not silently enforced
```

- Display all four numbers plus sanctioned load side by side.
- Default **Target Offset 80-90%**, not 100%: surplus is worth Rs 2.25/unit vs Rs 6.6-9.2 avoided for self-consumed units.
- Above 3 kW message must be conditional:
  - self-consumed marginal unit at Rs 7.5-9.15 -> payback ~4-5 yrs;
  - exported marginal unit at Rs 2.25 -> payback ~14-17 yrs.
- Show monthly surplus at the chosen offset, since net metering is monthly (billing-cycle) in Gujarat.
- Sanity check: 379.25 kWh/month, PR 0.75 -> S_demand = 3.07 kWp; the surveyed roof has 3.3 kWp. Formula validated.

---

## 4. Degradation and lifetime

Model = warranty baseline + technology presets + field-calibrated bands (hybrid A+B+C-lite+D-lite).

### 4.1 Presets

| Technology | First-year d1 | Annual d (warranty) | Vadodara base d | 25-yr retention (base) |
|---|---|---|---|---|
| Mono PERC | 2.0% | 0.45-0.55% | 0.65% | ~84% |
| TOPCon | 1.0% | 0.35-0.45% | 0.60% | ~85.5% |
| HJT | 0.5-1.0% | 0.25-0.38% | 0.55% | ~86.5% |
| Polycrystalline | 2.0-2.5% | 0.6-0.7% | 0.75% | ~82% |
| Unknown | 1.5% | 0.5% | 0.65% | ~84% |

Scenario band: optimistic 0.45%, base 0.60%, conservative 0.90%/yr. Hot-climate field data (0.8-0.9%/yr all-India) justifies the conservative case. Label warranty numbers as "warranty", not "expected".

### 4.2 Formulas

```
E1 = S_final x PSH x 365 x PR x (1 - d1)
Ey = E1 x (1 - d_annual)^(y-1),  y = 2..25
Total25 = E1 x (1 - (1-d)^25) / d
```

Keep soiling, availability and inverter losses separate from `d_annual`; never count a loss twice.

### 4.3 Field calibration (20 sites)

```
PR_energy = (lifetime_kwh / age) / (P_dc x 365 x PSH)
PR_snap   = live_AC_kW / (P_dc x POA/1000) / (1 + gamma x (Tcell - 25))
```
- Use PR_energy as primary; snapshot only as cross-check with POA > 400 W/m2.
- Aggregate with median + IQR + bootstrap 95% CI; clamp to [0.65, 0.85]; never fit multi-predictor regression on n=20.
- Flag site if |PR_energy - PR_snap_temp| > 0.10.
- Do not estimate degradation from the age-vs-PR cross-section (age is confounded with technology/soiling/installation year).

### 4.4 What the app displays

- Degradation curve (year 0-25) with base line, dashed warranty floor, P10-P90 band, snapshot dot with uncertainty.
- Expected life as ranges: module "25 yr warranty / 25-30+ expected"; inverter "10-15 yr, replace ~12".
- Payback marker with range; seasonal monthly yield bars (monsoon dip visible).
- Provenance badge on every number: measured on your roof / warranty / TMY computed / literature estimate.

### 4.5 What it must not claim

No guaranteed kWh, no exact loss attribution from one snapshot, no fitted Weibull, no 25-yr inverter life, no fault diagnosis (hot spots/PID/micro-cracks), no financial advice, no precision like "0.48%/yr" (say 0.5%).

---

## 5. Financial engine

### 5.1 Tariff (GERC, verify effective date)

Urban RGP energy slabs: Rs 3.05 (0-50), 3.50 (51-100), 4.15 (101-250), 5.20 (250+).
Fixed: Rs 15/25/45/70 per month for <=2 / 2-4 / 4-6 / >6 kW.
FPPAS: Rs 2.45/unit + 3.99% (quarterly). Electricity duty 15% urban.
Marginal avoided per slab (derived): Rs 6.58 / 7.12 / 7.89 / 9.15 per unit.
Surplus export: Rs 2.25/unit first 5 years (verify in signed agreement).

### 5.2 Monthly netting loop

```
for each month m:
  gen_m   = S_final x PSH_m x days_m x PR x degradation_factor(m)
  value_m = min(gen_m, cons_m) x retail_m  +  max(gen_m - cons_m, 0) x 2.25
```

Then: `Capex = S x cost_per_kW - subsidy(S)`; subtract O&M, cleaning, inverter at year 12; keep fixed charges in the post-solar bill.
Defaults: capex Rs 60,000/kW (range 50-75k for 1-3 kW), O&M Rs 3,000-8,000/yr from year 6, escalation 3% base (always show 0%), discount 6-8%, subsidy Rs 78,000 at 3 kW (zero marginal beyond).

Outputs: payback year with range, 25-yr net savings, NPV, IRR, LCOE, and a "what could go wrong" panel.

---

## 6. Load shifting

- Inputs: appliance usage or a default diurnal profile; shiftable loads (washing machine, dishwasher, EV, water heater, AC pre-cooling) into 9:00-16:00.
- Compute: improvement in self-consumption, bill reduction, and use the smart-meter ToU concession (60 paise/unit, 11:00-17:00) where applicable.
- Caveat: with monthly net metering, shifting mainly helps when generation exceeds monthly consumption (surplus months) or for ToU. The "22% reduction" must be reproduced by the model, not hardcoded.

---

## 7. OCR bill scanner

Pipeline: `bytes -> preprocess -> Tesseract -> parse_bill() -> MGVCLBill + issues -> confidence badges -> st.form confirmation -> sizing engine (requires user_confirmed=True)`.

- OCR: Tesseract 5.x, `--oem 3`, `eng` primary + `guj` secondary pass, `--psm 6` full page, `psm 7` label crops, digit whitelist on numeric crops.
- Preprocessing: OpenCV EXIF-aware decode -> resize 1800-2200 px -> Hough deskew -> CLAHE -> bilateral denoise -> adaptive threshold.
- Digital PDFs: `pdfplumber` text layer first; OCR only for photos.
- Schema (Pydantic v2): consumer_number, billing_month, bill_date, due_date, units_consumed_kwh, sanctioned_load_kw, tariff_category, slabs[], fixed_charges_inr, fppfa_inr, electricity_duty_inr, total_bill_inr, meter_number, per-field evidence.
- Validation: units range 0-5000; slab sum vs units +/-2; fixed charge vs load band; component sum vs total; month-over-month ratio 0.25-4x.
- Confidence: `0.5 x OCR + 0.3 x match + 0.2 x validation`; green >= 0.80, amber >= 0.55, red below. Manual entry always available.
- Privacy: local-only, no cloud OCR/LLM, telemetry off, in-memory processing, anonymized fixtures, `.gitignore` real bills.

---

## 8. Panel technology recommendation

Weighted scoring matrix (0-1 per factor, weighted sum = match %):

| Factor | Weight |
|---|---|
| Roof-area fit | 0.25 |
| Budget | 0.20 |
| Shading | 0.15 |
| Albedo/mounting (bifacial) | 0.10 |
| Temperature (coefficient) | 0.10 |
| Degradation | 0.10 |
| Target offset | 0.10 |

Show all four technologies, winner, runner-up, weakest factor, and "decision support, not final design". Bifacial is penalised when shaded or flush-mounted. Use the 20 records to calibrate ranges and sanity-check weights (+/-20% sensitivity), never to train a model.

---

## 9. Software architecture

```
solar-vadodara/
├─ app.py                     # Streamlit: Sizing | Savings | Bill scan | Report
├─ core/                      # pure functions, no Streamlit
│  ├─ units.py  irradiance.py  sizing.py  degradation.py  finance.py
├─ config/
│  ├─ psh_vadodara_2026.csv    # NASA POWER snapshot + metadata header
│  ├─ tariff_gerc.yaml  subsidies.yaml  calibration.json
├─ io/
│  ├─ schemas.py  survey_loader.py  bill_ocr.py
├─ scripts/
│  ├─ build_calibration.py  fetch_psh.py
├─ report/pdf_builder.py
├─ tests/
│  ├─ fixtures/example_site.json   # the 3.3 kWp record as golden input
│  └─ test_sizing.py  test_degradation.py  test_finance.py  test_validation.py
└─ requirements.txt
```

Rules: `core/` never imports Streamlit; all constants live in dated config with source comments; calibration is an offline artifact.

Stack (Dec 2026): Python 3.12/3.13, streamlit 1.68, pandas 3.1, numpy 2.x, plotly 7.2, pvlib 0.16 (optional), pdfplumber, pytesseract + Tesseract 5.5, reportlab 5.1, matplotlib for PDF charts. Avoid PaddleOCR and kaleido for the MVP.

---

## 10. Build order and team mapping

| Week | Milestone | Exit criteria |
|---|---|---|
| 1-2 | Sizing engine + units | Golden record: 379.25 kWh/mo, PR 0.75 -> 3.07 kWp +/-0.02; roof cap test |
| 2 | Degradation | E1/Ey monotonic; 25-yr sum matches closed form |
| 3 | Finance + tariff YAML | Slab boundary tests at 50/100/250; subsidy at 1.5/2.5/3/6 kW = 45k/69k/78k/78k |
| 4-5 | Streamlit UI + charts | Homeowner goes bill -> savings chart without code |
| 6 | OCR bill scan | Digital PDF extracts fields; photo path falls back to manual |
| 7 | PDF report | 2-page report with assumptions and sources |
| 8 | Polish + demo | End-to-end on 3 fixtures |

Team A (sizing + 25-yr yield): weeks 1-2. Team B (tariff + load shifting): week 3. Team C (UI + OCR + report): weeks 4-7.
Cut order if late: OCR -> PDF (browser print) -> pvlib tilt optimization.

---

## 11. Open verification list (before submission)

1. **Gujarat state top-up**: one report found a reported Oct-2026 top-up capped at 2.18 kWp with 3-year lock-in; another found none announced. Verify on GEDA/MGVCL.
2. **Current GERC net-metering regulation**: 2016 + Fourth Amendment 2024 vs new DRES Regulations 2026 (Notification 11/2026). Confirm which governs and the surplus rate.
3. **Sanctioned-load cap**: reports disagree whether residential net-metering capacity is tied to sanctioned load.
4. **Tariff effective date**: FY2025-26 vs FY2026-27 schedule; slab values appear unchanged.
5. **Global Solar Atlas PVOUT at Vadodara**: one-time lookup, record value and date.
6. **PM Surya Ghar end date** (31 Mar 2027 reported) and DCR/ALMM requirements.
7. **Gujarati OCR quality** on 3 real MGVCL bill photos before committing to OCR scope.
8. **Example record anomaly**: 36.4 C panel at 708 W/m2 suggests a shaded/cool-moment reading; don't calibrate PR on one snapshot.

---

## 12. One-paragraph summary

The app should size from the actual bill (or OCR'd bill) and roof, not from a 3.3 kW default; price self-consumed units at the marginal MGVCL slab and surplus at Rs 2.25; model degradation with technology presets plus Vadodara-specific bands rather than warranty numbers alone; treat inverter replacement and soiling as first-class costs; and present every number with a provenance label and a range. The 20-site survey calibrates PR and widens the bands - it cannot measure degradation, so the app must not claim to.
