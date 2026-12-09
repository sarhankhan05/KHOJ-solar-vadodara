# SolarScope mobile app (React + Capacitor)

The React app in `frontend/` is now **SolarScope**: a phone-first design that you can wrap as an Android/iOS app with Capacitor. The Python engines and API in `backend/` are unchanged.

## What the person sees

1. **Opening animation** (about 11 seconds, tap **Skip** any time): sunrise over Vadodara, a ray of sunlight landing on a solar panel, a home powering up, then the **SolarScope** name.
2. **Setup**: eight one-question screens (language, name, electricity use, meter load, roof size, roof material, goal, check). Big buttons, pictures instead of jargon, a **Listen** button that reads each question aloud when the phone has a voice for the chosen language. Answers are saved on the phone, so this happens once.
3. **Dashboard** with five tabs: **Home** (sun-and-house picture that matches the time of day and shows the real panel count, a "Sun Ring" showing how much of the bill goes away, month-by-month bill bars), **Money**, **Panels**, **Tips**, **Me**.

Languages: English, Hindi, Gujarati. Text size: Normal, Large, Extra large (Me tab). The detailed original screens are still available: **Me → Open the detailed view**, or add `?view=classic` to the address.

## Where things are

| Path | What it is |
| --- | --- |
| `frontend/src/app/screens/` | Splash, Onboarding (setup), Main (tabs and bottom navigation) |
| `frontend/src/app/tabs/` | Home, Money, Panels, Tips, Me |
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

## Reading the light bill (Tesseract)

The "Take a photo of my light bill" button sends the picture to the backend, which reads it with
Tesseract OCR. The app asks the backend first (`GET /api/bill/status`) and shows a plain-language
notice if reading is not switched on, so nobody finds out only after a failed scan.

**Install on the computer that runs the backend**

| System | Command |
|---|---|
| Windows | `winget install UB-Mannheim.TesseractOCR` (or the installer from the UB-Mannheim page), then restart the backend |
| Ubuntu | `sudo apt install tesseract-ocr` |
| Python | `pip install pytesseract opencv-python-headless pdfplumber pypdfium2` |

Gujarati text needs the `guj` language file: `python scripts/setup_tessdata.py` (optional; the bill
numbers are read with English).

**How a photo is read** (`backend/billing/bill_reader.py`, `bill_ocr.py`)

1. Shadows are flattened, the page is straightened, and the photo is read several ways
   (different cleaning and layout settings). It stops as soon as two reads agree.
2. Every read is parsed; reads are ranked by what the parser can actually use, not by Tesseract's
   own confidence. Digits read as letters (`O`→`0`, `l`→`1`) and one-letter typos in labels are repaired.
3. The reads vote per field. If they disagree on units or load, the app says so.
4. If the meter load is still missing, its row is read again at higher zoom.
5. Scanned PDFs (no text layer) are turned into pictures and read the same way.
6. The person always confirms the numbers before they reach the plan.

**Measuring it**: `python scripts/eval_ocr.py --n 30 --show-misses` draws synthetic bills in both
MGVCL layouts, makes them look like tilted, shadowed, blurry, compressed phone photos, and reports how
often units, load, month and total come out exactly right (about 93–100 % on the default hard set,
against 42 % for the load before this pipeline). Real bills differ, so please try yours and report misses.

## Opening animation photo

The sunlight scene uses `frontend/public/splash/solar-panel.jpg`. The bundled picture was generated
(`frontend/scripts/make_splash_image.py`) because stock-photo sites were not reachable while building.
To use a real photograph, replace that file with any portrait photo of solar panels (about 900 × 1600,
under 400 KB). The animated sunlight is drawn on top, so nothing else needs to change.
