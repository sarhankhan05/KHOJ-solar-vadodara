# SolarScope mobile app (React + Capacitor)

The React app in `frontend/` is now **SolarScope**: a phone-first design that you can wrap as an Android/iOS app with Capacitor. The Python engines and API in `backend/` are unchanged.

## What the person sees

1. **Opening animation** (about 11 seconds, tap **Skip** any time): sunrise over Vadodara, a ray of sunlight landing on a solar panel, a home powering up, then the **SolarScope** name.
2. **Setup**: eight one-question screens (language, name, electricity use, meter load, roof size, roof material, goal, check). Roof size shows a range on each option (up to 600, 600-1,000, 1,000-1,600 and over 1,600 sq ft, or the m² equivalents). Roof material has six pictures, the sixth being **Others / not sure**. The goal step offers *some*, *most*, *almost all* of the bill, or **Earn from extra power**: a bigger system (110, 125 or 150 % of use) whose extra units are sold to MGVCL. Big buttons, pictures instead of jargon, a **Listen** button that reads each question aloud when the phone has a voice for the chosen language. Answers are saved on the phone, so this happens once.
3. **Dashboard** with five tabs: **Home** (sun-and-house picture matching time of day and panel count, Sun Ring, monthly bill bars, net monthly savings including export credits), **Money** (payback, 25-year NPV, cash-flow chart, a *selling extra power* card in positive-offset mode, best-value offset curve, 25-year degradation band, year-by-year table), **Panels** (540–590 Wp comparison, inverter DC/AC ratio, shading & translated limit notices, weighted panel ranking), **Tips** (prioritized checklist + interactive daytime load-shifting share controls + an hour-by-hour plan: a chart of home use, shifted appliances and solar power from 6 am to 6 pm, the best time to run each appliance, a choice of whole year, summer, monsoon or winter, and an Excel download), **Me** (bill upload shortcut, language/text size, PDF report, and full advanced settings).

Languages: English, Hindi, Gujarati. Text size: Normal, Large, Extra large (Me tab). The detailed original screens are still available: **Me → Open the detailed view**, or add `?view=classic` to the address.

## Where things are

| Path | What it is |
| --- | --- |
| `frontend/src/app/screens/` | Splash, Onboarding (setup), Main (tabs and bottom navigation) |
| `frontend/src/app/tabs/` | Home, Money, Panels, Tips, Me |
| `frontend/src/app/components/shift/` | The load shifting guide shown in Tips (questions, plan, day, year, money, Excel) |
| `frontend/src/app/components/HourlyPlan.jsx` | The earlier hour-by-hour plan (no longer shown in Tips) |
| `frontend/src/app/art/` | The drawings: SunHero, SunRing, BillBars, roof pictures |
| `frontend/src/app/i18n/` | `en.js`, `hi.js`, `gu.js`, `tips.js` (advice text), `labels.js` |
| `frontend/src/app/theme.css` | Colours, type, buttons, the panel-cell card shape |
| `frontend/src/classic/` | The earlier desktop-style UI, kept as it was |
| `frontend/capacitor.config.json` | App id `com.solarscope.app`, web folder `dist` |

Nothing is calculated in React. Every number comes from `POST /api/calculate`.

## Build the mobile app

You need Node 24 or newer (Capacitor 9 requires it), Android Studio for Android, Xcode for iOS.

```bash
cd frontend
cp .env.example .env.production      # then set VITE_API_URL=https://your-server (HTTPS)
npm install
npx cap add android                  # once; add ios the same way on a Mac
npm run cap:android                  # builds, syncs, opens Android Studio
```

**The phone app needs a hosted backend.** The calculations run in Python, so deploy `backend/` (for example `uvicorn api.main:app` behind HTTPS) and put its address in `VITE_API_URL`. The API already allows the Capacitor origins (`capacitor://localhost`, `https://localhost`, `ionic://localhost`). To allow more, set `SOLAR_CORS_ORIGINS` (comma separated) on the server.

## Things to do before you publish

- **Have a native Hindi and Gujarati speaker read the translations** in `hi.js` and `gu.js`. They were written carefully but not reviewed by a native speaker. `npm run check:i18n` makes sure no language is missing a line.
- **Android back button**: add `@capacitor/app` and close the sheet or go to the previous question on `backButton`; today the hardware back button leaves the app.
- **Read-aloud** uses the phone's own voices. If a phone has no Hindi or Gujarati voice, the Listen button is hidden rather than reading badly.
- **App icon and native splash**: generate with `@capacitor/assets` from a 1024 px logo. The animated opening is drawn in the app itself.
- **Bill scanning** uploads the photo to your backend, so show a privacy line in the store listing (the app already says the bill is read once and not saved).

## Checks

```bash
cd frontend && npm run check:i18n    # all three languages complete
cd backend && pytest                 # engines, API and Streamlit parity
```

Useful for testing: open `/?splash=0` to skip the opening animation.

## Reading the light bill (PDF & Tesseract OCR)

The **"Upload bill (Photo or PDF)"** button sends the file (or optional pasted e-bill text) to the backend, which reads digital PDFs directly (`pdfplumber`), renders scanned PDFs (`pypdfium2`), or runs local Tesseract OCR (`bill_reader.py`, `bill_ocr.py`). The app checks `GET /api/bill/status` first and warns early if Tesseract is missing.

**Install on the computer that runs the backend**

| System | Command |
|---|---|
| Windows | `winget install UB-Mannheim.TesseractOCR` (or the installer from the UB-Mannheim page), then restart the backend |
| Ubuntu | `sudo apt install tesseract-ocr` |
| Python | Already included in `backend/requirements.txt` (`pytesseract`, `opencv-python`, `pdfplumber`, `pypdfium2`, `pandas`) |

Gujarati text uses `guj` traineddata (included in the Windows installer or downloaded via `python scripts/setup_tessdata.py`).

**How a bill is read** (`backend/billing/bill_reader.py`, `bill_ocr.py`, `bill_parser.py`)

1. Shadows are flattened, the page is straightened, and photos are read lazily across multiple preprocessing modes (including grid-line removal + `eng+guj` `--psm 11`/`6` for pre-printed paper tables), stopping early when two reads agree.
2. Every read is parsed and scored by usable fields (`clean_ocr_text` repairs `O`→`0`, `l`→`1`, and label typos). Format B e-bills cross-check `Reading Difference` when `Total Consumption` is cumulative/implausible against `Bill Total`, and bi-monthly billing periods (`2 months`) are inferred from date ranges, `May Jul Sep` history rows, or fixed-charge bands.
3. The reads vote per field; zoomed `second_look` recovers missing `H.P/K.W` / `હો.પા./કિ.વો.` rows.
4. Scanned PDFs (no text layer) are rendered into PNG pages via `pypdfium2` and read the same way.
5. The person always confirms the units, period, and meter load before they reach the plan.

**Measuring it**: `python scripts/eval_ocr.py --n 30 --show-misses` draws synthetic bills in both
MGVCL layouts, makes them look like tilted, shadowed, blurry, compressed phone photos, and reports how
often units, load, month and total come out exactly right (about 93–100 % on the default hard set,
against 42 % for the load before this pipeline). Real bills differ, so please try yours and report misses.

## Opening animation photo

The sunlight scene uses `frontend/public/splash/solar-panel.jpg`. The bundled picture was generated
(`frontend/scripts/make_splash_image.py`) because stock-photo sites were not reachable while building.
To use a real photograph, replace that file with any portrait photo of solar panels (about 900 × 1600,
under 400 KB). The animated sunlight is drawn on top, so nothing else needs to change.
