# Data and privacy

## 1. Two private datasets power this project

Neither is in the repository.

### Phase 1 survey workbook

Microsoft Forms export, 23 residential responses, 29 columns. Fields:

- **Location and bill baseline:** latitude/longitude, map link, sky weather,
  system age, sanctioned load, connection phase, average monthly units.
- **Roof and array audit:** usable roof area, roof surface type, shading level,
  panel type, brand/model, panel count, single-panel Wp, temperature
  coefficient, soiling level.
- **Irradiance, tilt and temperature:** POA irradiance, reflected irradiance,
  tilt, azimuth, panel surface temperature, ambient temperature.
- **Inverter readout:** live AC power, lifetime E-total.
- **Verification:** photos of the nameplate, irradiance meter, inverter and
  MGVCL bills.

The workbook also contains the surveyors' names and email addresses.

### Electricity bills

47 files in `Bills/` (11 text-layer PDFs, the rest phone photos). Each contains
a consumer number, name, address, meter number and payment details.

## 2. What the app does with them

- The survey workbook is read by `survey/loader.py`; the calibration is
  written to `config/calibration.json` by `scripts/build_calibration.py`.
- Bills are uploaded by the user at runtime, processed in memory
  (`pdfplumber` text layer or local Tesseract OCR), parsed into numeric
  fields, and shown for confirmation. Nothing is written to disk.
- No cloud OCR, no LLM, no analytics. Streamlit usage statistics are disabled
  in `.streamlit/config.toml`.

## 3. What is committed

| Artifact | Contains | Safe to publish |
|---|---|---|
| `config/calibration.json` | PR statistics, anonymous site IDs (`23000008`), capacities, ages, flags | Yes - no names, emails, addresses or bills |
| `core/irradiance.py` PSH values | Public NASA POWER data | Yes |
| `research/` reports | Public and internal research text | Yes - no personal data |
| Tests | Synthetic bills and a synthetic survey frame | Yes |

## 4. What must never be committed

- `Bills/` or any bill image/PDF,
- the survey `.xlsx` (it contains emails and names),
- `.venv/`, `tessdata/` (machine-specific / large),
- any file with a consumer number, meter number or address.

`.gitignore` blocks these patterns. If one is staged by mistake, see
`SECURITY.md`.

## 5. Reproducing the calibration

1. Obtain the workbook from the team (not from GitHub).
2. Put it in the repository root.
3. Run `python scripts/build_calibration.py`.
4. Review the printed flags before committing the new
   `config/calibration.json`.

## 6. Data quality notes from the 23 sites

- 13 sites are usable for PR calibration; 21 have at least one flag.
- Most flags are `snapshot_mismatch` (the one-time AC reading disagrees with
  the lifetime-based PR by more than 0.10) - expected from soiling, heat and
  meter timing.
- Several sites are outside the plausible PR range (0.15-1.22) - meter
  resets, wrong panel wattage or age errors. They are excluded, not silently
  averaged in.
- `Shading Level` was left blank on 16 of 23 responses, so shading is not used
  in calibration.

## 7. Retention

The app keeps nothing between sessions. The repository keeps only the
aggregate calibration artifact. Remove a teammate's access by rotating the
private data sharing channel, not by deleting a commit - git history retains
deleted files.
