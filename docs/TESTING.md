# Testing

## Run everything

```bash
cd backend
python -m unittest discover -s tests -v
```

Current status: **229 tests, 0 failures** (`1` skip for the `"OCR stack missing"` guard when Tesseract is installed; `3` `TestPhotoPipeline` checks also skip unless `tesseract` is on `PATH`). Run `cd frontend && npm run check:i18n` to verify English, Hindi, and Gujarati translation parity.

## Test groups

| File | Tests | What it protects |
|---|---|---|
| `test_sizing.py` | 9 | PSH annual value, specific yield, golden 3.3 kWp record, roof cap, flags, invalid input |
| `test_degradation.py` | 9 | F4-F7, closed form vs sum, monotonicity, scenario ordering, presets |
| `test_tariff.py` | 6 | Slab boundaries at 50/100/250, fixed-charge bands, FPPPA/duty, marginal rate, escalation |
| `test_finance.py` | 17 | Subsidy tiers, netting, surplus, payback, NPV, IRR, inverter year, sensitivity |
| `test_load_shift.py` | 12 | Appliance energy, seasonal export, ToU only, export arbitrage, %, validation |
| `test_shift_guide.py` | 49 | Load shifting guide: day model, catalogue, availability, energy conservation, net-metering value zero for lossless moves, net-billing value, smart-meter effect, advice rules, API validation, workbook sheets and charts |
| `test_load_profile.py` | 17 | Hourly plan: normalised shapes, energy conservation, window and headroom limits, self-consumption, unplaced energy, validation, month effect, money matches `load_shift`, `/api/calculate` unchanged, Excel export |
| `test_revenue.py` | 11 | Positive offset: 100 % cap by default, `allow_surplus` sizing and 150 % ceiling, roof limit, API opt-in, advice and sweep, PDF, normal results unchanged, sixth "Others" roof surface |
| `test_recommend.py` | 8 | Weights sum, ranking, per-technology scores, shading/albedo, roof constraint |
| `test_design.py` | 16 | Panel counts, roof fit, inverter sizes, offset sweep, advice rules |
| `test_survey.py` | 11 | Forms parsing (including Unicode minus), geofence, duplicates, PR metrics, calibration |
| `test_bill_parser.py` | 14 | Real MGVCL Format A/B & Gujarati spot-bill fields, `Reading Difference` cross-check, bi-monthly detection, validation |
| `test_bill_ocr.py` | 6 | PDF round-trip, preprocessing, real OCR read, dependency path |
| `test_bill_reader.py` | 22 | Multi-read voting, OCR typo cleanup, zoomed load-row fallback, `/api/bill/status` & `/api/bill/scan` |
| `test_pdf_report.py` | 2 | Report builds and contains its sections |
| `test_app.py` | 2 | Streamlit renders; changing the offset changes the recommendation |
| `test_api.py` | 18 | JSON API: Streamlit parity, input validation, PDF, bill scan, advice translation key sync |

## Kinds of tests

- **Golden test:** the surveyed 3.3 kWp site (379.25 kWh/month, PR ~0.75 ->
  3.07 kWp) is frozen as the canonical input. If a refactor changes the answer,
  this fails.
- **Boundary tests:** tariff slabs exactly at 50/100/250 units, subsidy at
  2/3 kWp, zero roof area, empty generation.
- **Invariant tests:** sum of the year curve equals the closed form; energy is
  monotonic with degradation; scenario ordering.
- **Round-trip test:** a PDF is generated with reportlab, extracted with
  pdfplumber, parsed, and the units are recovered.
- **UI smoke tests:** `streamlit.testing.v1.AppTest` runs `app.py` headlessly.

## OCR tests and skipping

`test_bill_ocr.py` skips the photo-OCR test when the Tesseract binary or the
Python packages are missing, so a fresh clone still passes without the
optional stack. When Tesseract is available it renders a bill image and checks
that `379` is read back.

## CI

`.github/workflows/tests.yml` runs the suite on Ubuntu with Python 3.12,
installing `tesseract-ocr` and `libgl1` so the OCR tests can run there too.

## Adding a test

1. Pick the module and add a method to its `tests/test_*.py`.
2. Prefer a hand-computed expected value with the formula written in a
   comment.
3. For a new formula, also add a row to `docs/FORMULAS.md`.
4. Run the full suite, not just the new file.
