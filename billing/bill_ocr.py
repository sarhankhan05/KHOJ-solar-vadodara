"""Text extraction from MGVCL bills: digital PDFs and photo OCR.

Dependencies are imported lazily so the app still runs when the optional OCR
stack is missing:

- PDF text layer: ``pdfplumber``.
- Photo preprocessing: OpenCV + Pillow.
- Photo OCR: ``pytesseract`` plus the Tesseract binary.

Tesseract is not on PATH after a default Windows install, so
:func:`find_tesseract` checks the standard install locations too.

Photo strategy: phone photos of bills are low-contrast, skewed and unevenly
lit, so one thresholded image is not reliable. We render three preprocessing
variants (plain grayscale, CLAHE + Otsu, adaptive threshold), OCR each with
``--oem 3 --psm 6`` and keep the read with the highest mean word confidence.
The chosen text and its confidence feed the parser's per-field confidence.

Privacy: everything runs locally, in memory. No cloud OCR, no LLM, no
telemetry. See ``research/ai-researcher/OCR_AND_RECOMMENDATION_RESEARCH.md``.
"""

from __future__ import annotations

import io
import math
import os
import shutil
from pathlib import Path

#: Default Tesseract configuration for full-page bill text.
TESSERACT_CONFIG = "--oem 3 --psm 6 -c preserve_interword_spaces=1"


#: Optional project-local traineddata (eng/osd/guj), see scripts/setup_tessdata.py.
TESSDATA_DIR = Path(__file__).resolve().parents[1] / "tessdata"


def _tesseract_config(psm: int) -> str:
    """Tesseract config for a given page-segmentation mode."""
    return f"--oem 3 --psm {psm} -c preserve_interword_spaces=1"

#: Target width for upscaling phone photos before OCR.
OCR_TARGET_WIDTH_PX = 2400

#: Common Windows install locations for the Tesseract binary.
_TESSERACT_CANDIDATES: tuple[str, ...] = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
)


class OCRDependencyError(RuntimeError):
    """Raised when photo OCR is requested but the OCR stack is not installed."""


def find_tesseract() -> str | None:
    """Locate the Tesseract binary: PATH first, then the Windows default paths."""
    found = shutil.which("tesseract")
    if found:
        return found
    for candidate in _TESSERACT_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    return None


def extract_pdf_text(source: bytes | str | Path) -> str:
    """Extract the text layer of a digital PDF with pdfplumber."""
    try:
        import pdfplumber
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise OCRDependencyError(
            "pdfplumber is required to read bill PDFs: pip install pdfplumber"
        ) from exc

    stream = io.BytesIO(source) if isinstance(source, bytes) else source
    with pdfplumber.open(stream) as pdf:
        pages = [page.extract_text() or "" for page in pdf.pages]
    text = "\n".join(pages).strip()
    if not text:
        raise ValueError(
            "This PDF has no text layer (it is a scan). Upload the page as an "
            "image so OCR can read it, or paste the bill text."
        )
    return text


def _decode_gray(image_bytes: bytes):
    """Decode image bytes to grayscale, honouring EXIF orientation for photos."""
    import cv2
    import numpy as np

    try:
        from PIL import Image, ImageOps

        with Image.open(io.BytesIO(image_bytes)) as pil:
            oriented = ImageOps.exif_transpose(pil).convert("L")
            return np.array(oriented)
    except Exception:  # noqa: BLE001 - fall back to OpenCV for non-photo inputs
        array = np.frombuffer(image_bytes, dtype=np.uint8)
        image = cv2.imdecode(array, cv2.IMREAD_GRAYSCALE)
        if image is None:
            raise ValueError("could not decode the image")
        return image


def _deskew(image):
    """Rotate by the median near-horizontal line angle (Hough transform).

    Photos of paper bills are often a few degrees off; Tesseract loses whole
    lines beyond ~3-5 degrees. Small corrections only (|angle| <= 15).
    """
    import cv2
    import numpy as np

    edges = cv2.Canny(image, 50, 150)
    lines = cv2.HoughLinesP(
        edges,
        1,
        np.pi / 180,
        threshold=100,
        minLineLength=max(image.shape[1] // 4, 50),
        maxLineGap=20,
    )
    if lines is None:
        return image
    angles = []
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
        if -15.0 <= angle <= 15.0:
            angles.append(angle)
    if not angles:
        return image
    median = float(np.median(angles))
    if abs(median) < 0.5:
        return image
    height, width = image.shape
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), median, 1.0)
    return cv2.warpAffine(
        image,
        matrix,
        (width, height),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def _upscale(image, target_width: int = OCR_TARGET_WIDTH_PX):
    import cv2

    height, width = image.shape
    if width >= target_width:
        return image
    scale = target_width / max(width, 1)
    return cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)


def _encode_png(image) -> bytes:
    import cv2

    ok, buffer = cv2.imencode(".png", image)
    if not ok:
        raise ValueError("could not encode the preprocessed image")
    return buffer.tobytes()


def _ocr_variants(image_bytes: bytes) -> list[bytes]:
    """PNG variants for OCR, from least to most aggressive preprocessing."""
    import cv2

    image = _deskew(_upscale(_decode_gray(image_bytes)))

    # 1) Plain grayscale: Tesseract's own binarisation often wins on photos.
    variants = [_encode_png(image)]

    # 2) Contrast-limited equalisation + edge-preserving denoise + Otsu.
    enhanced = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(image)
    enhanced = cv2.bilateralFilter(enhanced, 9, 75, 75)
    _, otsu = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    variants.append(_encode_png(otsu))

    # 3) Adaptive threshold for uneven phone lighting.
    blurred = cv2.medianBlur(image, 3)
    adaptive = cv2.adaptiveThreshold(
        blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15
    )
    variants.append(_encode_png(adaptive))
    return variants


def preprocess_image(image_bytes: bytes) -> bytes:
    """Single-image preprocessing helper (CLAHE + Otsu), kept for reuse/tests.

    Returns a PNG. The OCR path itself evaluates several variants and keeps
    the best read, see :func:`ocr_image`.
    """
    import cv2

    image = _upscale(_decode_gray(image_bytes))
    image = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(image)
    image = cv2.bilateralFilter(image, 9, 75, 75)
    _, image = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return _encode_png(image)


def _read_variant(png_bytes: bytes, lang: str, psm: int) -> tuple[str, float]:
    """OCR one PNG variant; returns (text, mean word confidence 0-1)."""
    import pytesseract
    from PIL import Image

    image = Image.open(io.BytesIO(png_bytes))
    config = _tesseract_config(psm)
    data = pytesseract.image_to_data(
        image, lang=lang, config=config, output_type=pytesseract.Output.DICT
    )
    confidences = [
        int(value)
        for value in data.get("conf", [])
        if str(value).strip() not in ("", "-1") and int(value) >= 0
    ]
    text = pytesseract.image_to_string(image, lang=lang, config=config)
    mean = sum(confidences) / len(confidences) / 100.0 if confidences else 0.0
    return text, mean


def ocr_image(image_bytes: bytes, lang: str = "eng") -> tuple[str, float | None]:
    """OCR a bill photo. Returns ``(text, mean_confidence_0_to_1)``.

    The Tesseract binary must be installed (UB Mannheim build on Windows).
    For Gujarati text the ``guj`` traineddata must be present in ``tessdata``.
    """
    try:
        import pytesseract
    except ImportError as exc:
        raise OCRDependencyError(
            "Photo OCR needs pytesseract and the Tesseract binary. Install "
            "pytesseract (pip install pytesseract), install Tesseract for Windows, "
            "and add it to PATH."
        ) from exc

    binary = find_tesseract()
    if binary is None:
        raise OCRDependencyError(
            "The Tesseract binary was not found. Install it from "
            "https://github.com/UB-Mannheim/tesseract/wiki and add it to PATH."
        )
    pytesseract.pytesseract.tesseract_cmd = binary
    if (TESSDATA_DIR / "eng.traineddata").is_file():
        # TESSDATA_PREFIX handles the space in the project path (a quoted
        # --tessdata-dir argument is passed through literally by pytesseract).
        os.environ["TESSDATA_PREFIX"] = str(TESSDATA_DIR)

    best_text, best_confidence = "", -1.0
    failures: list[str] = []
    variants = _ocr_variants(image_bytes)
    # Page segmentation: 6 (uniform block) works for clean bills, 3 (automatic)
    # recovers photos where the layout is fragmented. Keep the best read.
    attempts = [(variant, 6) for variant in variants] + [(variants[0], 3)]
    for variant, psm in attempts:
        try:
            text, confidence = _read_variant(variant, lang, psm)
        except Exception as exc:  # noqa: BLE001 - try the next variant
            failures.append(str(exc))
            continue
        if confidence > best_confidence:
            best_text, best_confidence = text, confidence

    if best_confidence < 0:
        raise RuntimeError(
            "OCR failed on all preprocessing variants: " + "; ".join(failures)
        )
    return best_text, best_confidence


def extract_bill_text(source: bytes, filename: str) -> tuple[str, float | None]:
    """Dispatch on file type: PDF text layer or photo OCR."""
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return extract_pdf_text(source), None
    if suffix in {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}:
        return ocr_image(source)
    raise ValueError(f"unsupported bill file type: {suffix or 'unknown'}")


__all__ = [
    "OCRDependencyError",
    "OCR_TARGET_WIDTH_PX",
    "TESSDATA_DIR",
    "TESSERACT_CONFIG",
    "extract_bill_text",
    "extract_pdf_text",
    "find_tesseract",
    "ocr_image",
    "preprocess_image",
]
