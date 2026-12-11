"""FastAPI application.

Run from the ``backend/`` folder::

    uvicorn api.main:app --reload --port 8000

Endpoints
---------
GET  /api/health       liveness check
GET  /api/meta         defaults, ranges and option lists for the inputs
POST /api/calculate    full result set for one set of inputs
POST /api/report       the PDF report for one set of inputs
GET  /api/shift/catalog        appliance sizes and routine options for the shifting guide
POST /api/shift/guide          the load-shifting guide (plan, money, chart data)
POST /api/shift/guide.xlsx     the same guide as an Excel workbook with charts
GET  /api/bill/status  can this machine read bill photos (Tesseract installed?)
POST /api/bill/scan    parse an MGVCL bill (PDF/photo upload or pasted text)

If ``frontend/dist`` exists (after ``npm run build``) it is served at ``/``,
so one process can serve the whole app.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from billing.bill_ocr import OCRDependencyError

from . import service
from .schemas import CalcInput, ProfileInput, ShiftGuideInput

MAX_BILL_BYTES = 10 * 1024 * 1024
ALLOWED_BILL_SUFFIXES = (".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp")

app = FastAPI(
    title="Vadodara Solar Sizer API",
    version="1.0.0",
    description="JSON API over the existing sizing, finance and billing engines.",
)

# Browser dev servers plus the origins a Capacitor app uses
# (Android: http(s)://localhost, iOS: capacitor://localhost).
# Add your own hosted frontend with SOLAR_CORS_ORIGINS="https://a.example,https://b.example".
_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost",
    "https://localhost",
    "capacitor://localhost",
    "ionic://localhost",
]
_ORIGINS += [o.strip() for o in os.environ.get("SOLAR_CORS_ORIGINS", "").split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.exception_handler(service.InputError)
async def _input_error(_request, exc: service.InputError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/meta")
def get_meta() -> dict:
    return service.meta()


@app.post("/api/calculate")
def calculate(inp: CalcInput) -> dict:
    return service.payload(service.compute(inp))


@app.post("/api/report")
def report(inp: CalcInput) -> Response:
    pdf = service.report_pdf(service.compute(inp))
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="vadodara-solar-report.pdf"'},
    )


@app.post("/api/load-profile")
def load_profile(inp: ProfileInput) -> dict:
    """Hour-by-hour load-shifting plan. Optional: nothing else depends on it."""
    return service.load_profile(inp)


@app.post("/api/load-profile.xlsx")
def load_profile_xlsx(inp: ProfileInput) -> Response:
    return Response(
        content=service.load_profile_xlsx(inp),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="load-shifting-plan.xlsx"'},
    )


@app.get("/api/shift/catalog")
def shift_catalog() -> dict:
    """Appliance sizes, defaults and routine options for the load-shifting guide."""
    return service.shift_catalog()


@app.post("/api/shift/guide")
def shift_guide(inp: ShiftGuideInput) -> dict:
    """Load-shifting guide: when to run each appliance, what it is worth, and charts' data."""
    return service.shift_guide(inp)


@app.post("/api/shift/guide.xlsx")
def shift_guide_xlsx(inp: ShiftGuideInput) -> Response:
    return Response(
        content=service.shift_guide_xlsx(inp),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="solarscope-load-shifting-guide.xlsx"'},
    )


@app.get("/api/bill/status")
def bill_status() -> dict:
    return service.bill_status()


@app.post("/api/bill/scan")
async def scan_bill(
    file: UploadFile | None = File(None),
    text: str | None = Form(None),
) -> dict:
    data: bytes | None = None
    filename: str | None = None
    if file is not None and file.filename:
        filename = file.filename
        if not filename.lower().endswith(ALLOWED_BILL_SUFFIXES):
            raise HTTPException(422, "Upload a PDF, PNG or JPG bill.")
        data = await file.read(MAX_BILL_BYTES + 1)
        if len(data) > MAX_BILL_BYTES:
            raise HTTPException(413, "That file is larger than 10 MB.")
    try:
        # Bills are read in memory only: nothing is stored or logged.
        return service.scan_bill(data, filename, text)
    except OCRDependencyError as exc:
        raise HTTPException(422, str(exc)) from exc
    except service.InputError:
        raise
    except Exception as exc:  # noqa: BLE001 - same catch-all as the Streamlit UI
        raise HTTPException(422, f"Could not read the bill: {exc}") from exc


# Serve the built React app when it exists (production / single-process mode).
_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _DIST.is_dir():
    app.mount("/", StaticFiles(directory=_DIST, html=True), name="frontend")
