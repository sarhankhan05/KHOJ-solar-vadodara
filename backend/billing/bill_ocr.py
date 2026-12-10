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


# ---------------------------------------------------------------------------
# Multi-read pipeline (v2)
#
# A single OCR pass is fragile on phone photos. The v2 pipeline flattens
# shadows, tries several binarisations / segmentation modes lazily, keeps word
# boxes for a targeted "second look" at a row, and lets bill_reader.py vote
# between the reads. Everything above stays available and unchanged.
# ---------------------------------------------------------------------------

from dataclasses import dataclass, field as _dc_field


@dataclass
class OcrRead:
    """One OCR pass: text, mean word confidence and word boxes."""

    text: str
    confidence: float
    tag: str
    words: list[tuple[str, int, int, int, int]] = _dc_field(default_factory=list)
    image: object = None  # the preprocessed numpy image this read came from


def _setup_tesseract():
    """Import pytesseract and point it at the binary. Raises OCRDependencyError."""
    try:
        import pytesseract
    except ImportError as exc:
        raise OCRDependencyError(
            "Photo reading needs the pytesseract package. Run: pip install pytesseract"
        ) from exc
    binary = find_tesseract()
    if binary is None:
        raise OCRDependencyError(
            "Tesseract is not installed on the computer running the backend. "
            "Windows: run  winget install UB-Mannheim.TesseractOCR  (or download it from "
            "https://github.com/UB-Mannheim/tesseract/wiki), then restart the backend."
        )
    pytesseract.pytesseract.tesseract_cmd = binary
    if (TESSDATA_DIR / "eng.traineddata").is_file():
        os.environ["TESSDATA_PREFIX"] = str(TESSDATA_DIR)
    return pytesseract


def ocr_status() -> dict:
    """What the OCR stack can do on this machine (for /api/bill/status)."""
    info: dict = {
        "pytesseract": False,
        "opencv": False,
        "pdf_text": False,
        "pdf_render": False,
        "tesseract_path": None,
        "tesseract_version": None,
        "languages": [],
        "ready": False,
        "hint": None,
    }
    for key, module in (
        ("pytesseract", "pytesseract"),
        ("opencv", "cv2"),
        ("pdf_text", "pdfplumber"),
        ("pdf_render", "pypdfium2"),
    ):
        try:
            __import__(module)
            info[key] = True
        except ImportError:
            pass
    binary = find_tesseract()
    info["tesseract_path"] = binary
    if binary and info["pytesseract"]:
        try:
            pt = _setup_tesseract()
            info["tesseract_version"] = str(pt.get_tesseract_version())
            info["languages"] = sorted(
                lang for lang in pt.get_languages(config="") if lang != "osd"
            )
        except Exception as exc:  # noqa: BLE001 - status must never raise
            info["hint"] = f"Tesseract was found but could not run: {exc}"
    info["ready"] = bool(binary and info["pytesseract"] and info["opencv"])
    if not info["ready"] and info["hint"] is None:
        if not info["pytesseract"]:
            info["hint"] = "Run: pip install pytesseract opencv-python-headless"
        elif not info["opencv"]:
            info["hint"] = "Run: pip install opencv-python-headless"
        else:
            info["hint"] = (
                "Install Tesseract: winget install UB-Mannheim.TesseractOCR "
                "(Windows) or sudo apt install tesseract-ocr (Linux), then restart the backend."
            )
    return info


def _flatten_shadow(gray):
    """Divide out the slowly varying background so shadows and glare vanish.

    Works on a quarter-size copy (fast), then scales the background back up.
    """
    import cv2

    h, w = gray.shape
    small = cv2.resize(gray, (max(w // 4, 8), max(h // 4, 8)), interpolation=cv2.INTER_AREA)
    k = max(15, (min(small.shape) // 6) | 1)
    # Closing removes dark text strokes, leaving paper brightness.
    bg = cv2.morphologyEx(small, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    bg = cv2.GaussianBlur(bg, (0, 0), k / 2.5)
    bg = cv2.resize(bg, (w, h), interpolation=cv2.INTER_CUBIC)
    flat = cv2.divide(gray, bg, scale=255)
    return flat


def _prepare_gray(image_bytes: bytes):
    """Decode, cap/upscale to a good OCR width, flatten shadows, deskew."""
    import cv2

    gray = _decode_gray(image_bytes)
    height, width = gray.shape
    if width > 3600:  # huge camera frames: downscale, text is still crisp
        scale = 3000 / width
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = _upscale(gray)
    flat = _flatten_shadow(gray)
    return _deskew(flat), _deskew(gray)


def _variant_images(flat, plain) -> dict:
    """Lazy builders for the OCR variants, keyed by tag."""
    import cv2

    def sharp():
        blurred = cv2.GaussianBlur(flat, (0, 0), 1.2)
        return cv2.addWeighted(flat, 1.6, blurred, -0.6, 0)

    def otsu():
        denoised = cv2.fastNlMeansDenoising(flat, None, 8, 7, 21)
        _, out = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        return out

    def adaptive():
        out = cv2.adaptiveThreshold(
            cv2.medianBlur(flat, 3), 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 41, 12
        )
        return out

    def gridless():
        thr = cv2.adaptiveThreshold(
            flat, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 41, 12
        )
        h_lines = cv2.morphologyEx(
            thr, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (75, 1))
        )
        v_lines = cv2.morphologyEx(
            thr, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 75))
        )
        grid = cv2.dilate(cv2.bitwise_or(h_lines, v_lines), cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2)))
        return 255 - cv2.subtract(thr, grid)

    def plain_clahe():
        return cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(plain)

    return {
        "flat": lambda: flat,
        "sharp": sharp,
        "otsu": otsu,
        "adaptive": adaptive,
        "gridless": gridless,
        "plain": plain_clahe,
    }


def _run_tesseract(image, lang: str, psm: int, tag: str) -> OcrRead:
    """One Tesseract pass using a single image_to_data call (text is rebuilt from it)."""
    pytesseract = _setup_tesseract()
    from PIL import Image

    pil = Image.fromarray(image)
    data = pytesseract.image_to_data(
        pil, lang=lang, config=_tesseract_config(psm), output_type=pytesseract.Output.DICT
    )
    lines: dict[tuple[int, int, int], list[tuple[int, str]]] = {}
    words: list[tuple[str, int, int, int, int]] = []
    confs: list[int] = []
    for i, raw in enumerate(data["text"]):
        word = str(raw).strip()
        if not word:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append((int(data["left"][i]), word))
        words.append((word, int(data["left"][i]), int(data["top"][i]), int(data["width"][i]), int(data["height"][i])))
        try:
            conf = int(float(data["conf"][i]))
        except (TypeError, ValueError):
            conf = -1
        if conf >= 0:
            confs.append(conf)
    text = "\n".join(" ".join(w for _, w in sorted(items)) for _, items in sorted(lines.items()))
    mean = sum(confs) / len(confs) / 100.0 if confs else 0.0
    return OcrRead(text=text, confidence=mean, tag=f"{tag}/psm{psm}", words=words, image=image)


def _rotate_by_osd(image, lang: str = "eng"):
    """Rotate upright using Tesseract's orientation detection; no-op if unavailable."""
    import cv2

    try:
        pytesseract = _setup_tesseract()
        osd = pytesseract.image_to_osd(image, config="--psm 0", output_type=pytesseract.Output.DICT)
    except Exception:  # noqa: BLE001 - osd data may be missing or text too sparse
        return image, 0
    angle = int(osd.get("rotate", 0) or 0)
    if angle == 0 or float(osd.get("orientation_conf", 0) or 0) < 2.0:
        return image, 0
    code = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}.get(angle)
    return (cv2.rotate(image, code), angle) if code is not None else (image, 0)


def second_look(read: OcrRead, header_pattern: str, lang: str = "eng") -> str | None:
    """Re-OCR the line(s) just below a header word at higher zoom.

    Used for small table rows (e.g. the H.P/K.W row of Format A) that the full
    page pass glues together. Returns the recognised row text or ``None``.
    """
    import re

    import cv2

    if read.image is None:
        return None
    anchor = next((w for w in read.words if re.search(header_pattern, w[0], re.IGNORECASE)), None)
    if anchor is None:
        return None
    _, _, top, _, height = anchor
    image = read.image
    y0 = max(top + int(height * 0.9), 0)
    y1 = min(top + int(height * 3.6), image.shape[0])
    if y1 - y0 < 8:
        return None
    band = image[y0:y1, :]
    band = cv2.resize(band, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
    band = cv2.copyMakeBorder(band, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    pytesseract = _setup_tesseract()
    from PIL import Image

    out = pytesseract.image_to_string(
        Image.fromarray(band),
        lang=lang,
        config="--oem 3 --psm 6 -c preserve_interword_spaces=1 "
        "-c tessedit_char_whitelist=TS0123456789.- ",
    )
    rows = [row.strip() for row in out.splitlines() if re.search(r"\d", row)]
    return rows[0] if rows else None


def iter_ocr_reads(image_bytes: bytes, lang: str = "eng"):
    """Yield OcrRead objects, best strategies first, one at a time.

    The caller (bill_reader.read_bill) stops pulling as soon as the reads agree,
    so clean photos cost two passes and hard ones up to seven.
    """
    _setup_tesseract()  # fail fast with a useful message
    flat, plain = _prepare_gray(image_bytes)
    builders = _variant_images(flat, plain)
    plan = [
        ("flat", 6),
        ("otsu", 6),
        ("sharp", 4),
        ("adaptive", 6),
        ("gridless", 11),
        ("gridless", 6),
        ("plain", 6),
        ("flat", 3),
    ]
    available_langs: set[str] = set()
    try:
        available_langs = set(_setup_tesseract().get_languages(config=""))
    except Exception:  # noqa: BLE001 - best-effort check only
        pass
    cache: dict[str, object] = {}
    rotated = False
    for tag, psm in plan:
        image = cache.get(tag)
        if image is None:
            image = cache[tag] = builders[tag]()
        pass_lang = (
            "eng+guj"
            if tag == "gridless" and lang == "eng" and "guj" in available_langs
            else lang
        )
        try:
            read = _run_tesseract(image, pass_lang, psm, tag)
        except Exception:  # noqa: BLE001 - keep going with the other variants
            continue
        yield read
        # A first read full of noise often means a sideways photo: try the OSD turn once.
        if not rotated and tag == "flat" and (read.confidence < 0.55 or len(read.words) < 25):
            rotated = True
            turned, angle = _rotate_by_osd(image, lang)
            if angle:
                flat = turned
                cache = {"flat": turned}
                builders = _variant_images(flat, cv2_rotate_like(plain, angle))


def cv2_rotate_like(image, angle: int):
    import cv2

    code = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}.get(angle)
    return cv2.rotate(image, code) if code is not None else image


def pdf_page_images(source: bytes, max_pages: int = 2, scale: float = 3.0) -> list[bytes]:
    """Render PDF pages to PNG bytes (for scanned PDFs without a text layer)."""
    import io as _io

    try:
        import pypdfium2 as pdfium
    except ImportError as exc:
        raise OCRDependencyError(
            "This PDF is a scan. To read scans, run: pip install pypdfium2"
        ) from exc
    pdf = pdfium.PdfDocument(source)
    out: list[bytes] = []
    for index in range(min(len(pdf), max_pages)):
        pil = pdf[index].render(scale=scale).to_pil()
        buffer = _io.BytesIO()
        pil.convert("L").save(buffer, format="PNG")
        out.append(buffer.getvalue())
    return out


def extract_bill_text(source: bytes, filename: str) -> tuple[str, float | None]:
    """Dispatch on file type: PDF text layer or photo OCR.

    Photos go through the multi-read pipeline in :mod:`billing.bill_reader`;
    this returns the text of the best read (kept for older callers and tests).
    """
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        try:
            return extract_pdf_text(source), None
        except ValueError:
            from .bill_reader import read_pdf

            result = read_pdf(source)
            return result.text, result.ocr_confidence
    if suffix in {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}:
        from .bill_reader import read_bill

        result = read_bill(source, filename)
        return result.text, result.ocr_confidence
    raise ValueError(f"unsupported bill file type: {suffix or 'unknown'}")


__all__ = [
    "OcrRead",
    "OCRDependencyError",
    "iter_ocr_reads",
    "ocr_status",
    "pdf_page_images",
    "second_look",
    "OCR_TARGET_WIDTH_PX",
    "TESSDATA_DIR",
    "TESSERACT_CONFIG",
    "extract_bill_text",
    "extract_pdf_text",
    "find_tesseract",
    "ocr_image",
    "preprocess_image",
]
