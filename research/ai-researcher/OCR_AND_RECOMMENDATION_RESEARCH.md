# OCR & Panel-Technology Recommendation Research

**Project:** KHOJ solar sizing app (residential only) · Vadodara, Gujarat · MGVCL
**Stack:** Python + Streamlit · local-only processing
**Status:** Research report for the student team · no GSD planning state assumed
**Date:** 2026-12-06

---

## 1. Executive summary

### The one-line recommendation

Use **Tesseract 5 (LSTM, `--oem 3`) with the `eng` and `guj` language packs**, wrapped in **OpenCV preprocessing**, parsed by a **label-anchored template parser**, validated by **Pydantic + cross-field rules**, and gated behind a **Streamlit confirmation form** that the user must submit before any value reaches the sizing engine. Use a **transparent weighted scoring matrix** (not ML) for panel-technology advice, because ~20 unlabeled field records cannot train or validate a classifier.

### Why this stack

1. **Gujarati support is the deciding constraint.** Tesseract publishes an official `guj` traineddata model. EasyOCR's released character set has no Gujarati entry (checked: `easyocr/character/gu_char.txt` is absent), and PaddleOCR, docTR and TrOCR advertise English/Latin or other Indic scripts, not Gujarati. A bilingual MGVCL bill therefore points to Tesseract.
2. **The critical fields are numeric.** Consumer number, units, sanctioned load, fixed charges, FPPFA and totals are digits. Tesseract with `--psm 6`, a digit whitelist on numeric crops, and good preprocessing handles printed digits well at 300 DPI-equivalent resolution.
3. **Windows + Streamlit friction is lowest.** The UB Mannheim installer plus `pip install pytesseract` works without PyTorch/Paddle runtime downloads. No model weights are fetched at first run (important for an offline, privacy-first app).
4. **Confidence and boxes are available.** `pytesseract.image_to_data` returns per-word confidence and bounding boxes, which is exactly what a "never silently drive the sizing engine" UX needs.
5. **20 samples is not a dataset.** A rule-based recommendation matrix is explainable, testable and calibratable; an ML model on 20 records would be overfit, unexplainable and impossible to validate.

### What NOT to build in v1

- No cloud OCR (Google Vision, Azure Document Intelligence, OCR.space) — bills contain personal data.
- No LLM in the bill path — not needed for field extraction, and it creates a privacy and hallucination surface.
- No EasyOCR/PaddleOCR dependency in v1 — heavy downloads, no Gujarati, no benefit over Tesseract for this task.
- No trained ML panel classifier.

---

## 2. OCR engine comparison

### 2.1 Comparison table

| Criterion | **Tesseract 5.x** | **PaddleOCR 3.x** | **EasyOCR 1.7.x** | **docTR (python-doctr)** | **TrOCR (transformers)** |
|---|---|---|---|---|---|
| Type | Classic LSTM OCR engine | Detection + recognition + document parsing | CRAFT detector + CRNN recognizer | Two-stage deep OCR | Transformer line recognizer |
| English accuracy (clean print) | Good | Excellent | Good | Very good | Excellent (line level) |
| English accuracy (phone photo) | Moderate (preprocessing-dependent) | Very good | Good | Good | Good (needs line crops) |
| **Gujarati** | **Yes — official `guj.traineddata`** | Not documented (100+ languages advertised; verify script coverage) | **No** (no Gujarati character set in the released model; Devanagari scripts are supported) | No (Latin/English recognition models) | No (English printed/handwritten checkpoints) |
| Table / layout handling | PSM modes + word boxes; **no table model** (documented weakness) | Excellent (PP-StructureV3, table cells, Markdown/JSON) | Word boxes only | Layout regions + table structure (`detect_tables=True`) | None (line-level only) |
| CPU / GPU | CPU only; very fast | CPU or GPU | CPU or GPU (PyTorch) | CPU or GPU (PyTorch) | CPU or GPU (PyTorch) |
| Windows support | Excellent (UB Mannheim installer) | Supported (Python 3.9–3.13 per project badge; Paddle runtime install can be finicky) | Supported (`pip install easyocr`; install torch first) | Supported (PyTorch) | Supported (PyTorch) |
| License | Apache-2.0 | Apache-2.0 | Apache-2.0 | Apache-2.0 | Apache-2.0 (check individual checkpoint) |
| Install weight | Very light | Heavy (Paddle runtime) | Heavy (PyTorch ~GBs) | Heavy (PyTorch) | Heavy (PyTorch + HF weights) |
| Model download at first use | No (traineddata installed locally) | Yes | Yes | Yes | Yes |
| Confidence scores | Per word (`image_to_data`) | Per line/box | Per box | Per word | Sequence logits (no simple calibrated confidence) |
| Streamlit integration | Trivial (`pytesseract`) | Moderate | Easy | Easy | Moderate (needs detector + line crops) |
| **Verdict for this project** | **Primary** | Optional English-only upgrade | Fallback only (English) | Not suitable | Research only |

### 2.2 Engine notes

**Tesseract 5.x**
- Apache-2.0, maintained by Google/community, installable on Windows from UB Mannheim.
- The engine is CPU-only and fast (roughly 0.5–2 s for a 2000 px bill page on a laptop).
- Official traineddata sets: `tessdata_fast` (default, fastest), `tessdata_best` (most accurate, slower, retrainable), and the legacy `tessdata`. `guj`, `eng` and `osd` are all available.
- The documented weak spot is tables: "tesseract has a problem to recognize text/data from tables … without custom segmentation/layout analysis." For a utility bill this is acceptable because the bill is a known template and the fields are label-anchored; see §4.
- `image_to_data` returns `level`, `page_num`, `block_num`, `par_num`, `line_num`, `word_num`, `left`, `top`, `width`, `height`, `conf`, `text` — enough to reconstruct lines and locate a field.

**PaddleOCR 3.x**
- Excellent document AI: PP-OCRv6, PP-StructureV3, table cell coordinates, PDF→Markdown/JSON, VLM variant.
- 100+ languages advertised, but Gujarati is not documented in the material reviewed. Devanagari is a different script from Gujarati, so a Hindi model is not a Gujarati model. Verify with `reader.list…`/language list before assuming support.
- Best choice if the team ever gets English-only bills and wants maximum accuracy with a document parser. Its Paddle runtime is a real install risk on a student Windows laptop, and the app does not need PP-Structure for a one-page bill.

**EasyOCR 1.7.x**
- Simple API: `Reader(['en'], gpu=False).readtext(image)` returns `(bbox, text, confidence)`.
- 80+ languages, but the released character/dictionary set has no Gujarati (`gu_char.txt` absent). Devanagari-script languages are supported; Gujarati is not the same script.
- PyTorch dependency is heavy; CPU inference on a bill page is several seconds after model load. Only worth it as an optional English fallback if Tesseract fails on a particular photo.

**docTR**
- Clean PyTorch document OCR with detection + recognition, layout regions, table structure and KIE. Excellent engineering.
- Recognition models are Latin-script/English; no Gujarati. Adds PyTorch weight for no gain over Tesseract on this bill.

**TrOCR**
- Strong line-level transformer recognizer (printed and handwritten English checkpoints).
- Needs a separate detector to find lines, has no table/layout understanding, no Gujarati, and is slow on CPU. Not appropriate for a multi-field bill in a Streamlit app.

**Also considered and rejected:** Surya/Docling/Donut/PaddleOCR-VL. They are heavier, mostly English/Latin, and the VLM route adds model-download and privacy complexity for a one-page template bill.

### 2.3 Sources for this comparison

- Tesseract installation: <https://tesseract-ocr.github.io/tessdoc/Installation.html>
- Tesseract quality guidance (DPI, deskew, binarisation, PSM, whitelist, tables): <https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html>
- Tesseract language data (includes `guj`): <https://tesseract-ocr.github.io/tessdoc/Data-Files.html>
- EasyOCR: <https://github.com/JaidedAI/EasyOCR>
- PaddleOCR: <https://github.com/PaddlePaddle/PaddleOCR>
- docTR: <https://github.com/mindee/doctr>
- TrOCR: <https://huggingface.co/docs/transformers/model_doc/trocr>
- Streamlit uploader: <https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader>
- Streamlit caching: <https://docs.streamlit.io/develop/concepts/architecture/caching>
- Streamlit session state: <https://docs.streamlit.io/develop/concepts/architecture/session-state>
- Streamlit status: <https://docs.streamlit.io/develop/api-reference/status/st.status>

> Tariff figures deliberately have no source table here: public bill calculators disagree on slab rates, duty and FPPAS. The app must read them from the bill or a versioned config filled from the current GERC/MGVCL tariff order.

---

## 3. Framework quick reference (Tesseract + OpenCV + Pydantic + Streamlit)

This is the "chosen framework" for the document-AI component. There is no LLM agent framework in v1; the GSD `ai-frameworks.md` matrix applies to agent/RAG frameworks, not to classical OCR. If an LLM explanation layer is added later, keep it local and never send bill contents to it.

### 3.1 Installation (Windows)

```bat
:: 1. Install the Tesseract engine (UB Mannheim build, Tesseract 5.x)
::    https://github.com/UB-Mannheim/tesseract/wiki
::    During setup, tick "Gujarati" under Additional language data.
::    Default install dir: C:\Program Files\Tesseract-OCR

:: 2. Verify
tesseract --version
tesseract --list-langs
:: expect: eng, guj, osd (at minimum)

:: 3. Python environment
python -m venv .venv
.venv\Scripts\activate
pip install streamlit opencv-python-headless pytesseract pillow pydantic numpy
```

`requirements.txt` for v1:

```text
streamlit>=1.40,<2
opencv-python-headless>=4.9,<5
pytesseract>=0.3.13
Pillow>=10
pydantic>=2.7,<3
numpy>=1.26,<3
```

Pin the exact versions your team resolves, and record them in the repo. `opencv-python-headless` avoids GUI dependencies; use plain `opencv-python` only if you need `cv2.imshow` in a notebook.

### 3.2 Key imports

```python
import cv2
import numpy as np
import pytesseract
from pytesseract import Output
from PIL import Image, ImageOps
from pydantic import BaseModel, Field, field_validator
import streamlit as st
```

### 3.3 Minimal entry point (copy-paste runnable)

```python
# quick_ocr.py
import cv2
import pytesseract

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

img = cv2.imread("bill.png", cv2.IMREAD_GRAYSCALE)
if img is None:
    raise SystemExit("Could not read bill.png")

text = pytesseract.image_to_string(img, lang="eng", config="--oem 3 --psm 6")
print(text)
```

If the path contains non-ASCII characters, use `cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)`; `cv2.imread` is unreliable on non-ASCII Windows paths. In the app, images arrive as bytes, so use `cv2.imdecode`/Pillow anyway.

### 3.4 Abstractions in context

| Abstraction | What it is | Where it shows up in this app |
|---|---|---|
| `traineddata` | Language model file (`eng`, `guj`, `osd`) in `tessdata` | `C:\Program Files\Tesseract-OCR\tessdata`; `--tessdata-dir` if custom |
| PSM (page segmentation mode) | How Tesseract groups text | `--psm 6` for a uniform bill block; `--psm 4` for columns; `--psm 11` for sparse labels; `--psm 0` for orientation |
| Word box + confidence | `left/top/width/height`, `conf` (0–100) | Confidence badges and field evidence in the UI |
| Tesseract config variables | `tessedit_char_whitelist`, `load_system_dawg`, `load_freq_dawg` | Digit-only crops; disabling dictionary bias on codes |
| OCR result object | Our `OcrResult(text, words, mean_conf)` | Boundary between OCR and the MGVCL parser |

### 3.5 Pitfalls specific to Tesseract on utility bills

1. **Too-low resolution.** Tesseract wants ~300 DPI; capital letters around 20–30 px. A 600 px-wide phone photo of an A4 bill is far too small. Resize so the shorter side is ~1800–2200 px before OCR. Why it bites: line segmentation merges characters and digits become unreadable.
2. **Skew.** Even 3–5° destroys line segmentation. Deskew before OCR. Why it bites: a bill has many short numeric lines; skew merges them into garbage.
3. **Tables are not Tesseract's strength.** The official docs say table recognition needs custom segmentation/layout analysis. Do not expect the OCR text to preserve rows and columns; anchor on labels instead. Why it bites: units and slab amounts can end up on different lines.
4. **`eng+guj` can hurt digits.** Mixing scripts enlarges the character set and dictionary. Run `eng` for numeric fields and a `guj` pass only for Gujarati labels/month names. Why it bites: `guj` may reinterpret digits as Gujarati glyphs.
5. **Dictionary bias on codes.** Consumer numbers and meter numbers are not words. Set `-c load_system_dawg=0 -c load_freq_dawg=0` for those crops, and use `tessedit_char_whitelist` on digit-only crops. Why it bites: Tesseract "corrects" a number into a word.
6. **Inverted or transparent images.** Tesseract 4/5 expects dark text on a light background; remove alpha. Why it bites: negative scans produce empty output.
7. **Huge or missing borders.** A big dark scan border is read as characters; a tightly cropped word with no border can be missed. Crop the page and add ~20 px of white margin.
8. **Calling OCR twice.** `image_to_string` + `image_to_data` doubles runtime. Do one `image_to_data` pass and reconstruct lines from it.
9. **`TESSDATA_PREFIX` mismatch.** If `--list-langs` works in the shell but not Python, set `TESSDATA_PREFIX` or pass `--tessdata-dir`. Why it bites: the app silently falls back to `eng` only.
10. **Thread/process assumptions.** `pytesseract` launches the Tesseract binary per call; it is safe from Streamlit's script thread, but do not share Tesseract handles across threads. Keep one OCR per rerun and cache results.

### 3.6 Recommended project layout

```text
D:\KHOJ Project\
├── app\
│   ├── Home.py
│   └── pages\
│       ├── 1_Bill_Scanner.py
│       └── 2_Panel_Advisor.py
├── src\khoj\
│   ├── ocr\
│   │   ├── preprocess.py
│   │   ├── engine.py
│   │   └── types.py
│   ├── extraction\
│   │   ├── schema.py
│   │   ├── mgvcl.py
│   │   ├── validate.py
│   │   └── tariff.py
│   ├── recommend\
│   │   ├── panels.py
│   │   └── scoring.py
│   └── privacy\
│       └── redact.py
├── tests\
│   ├── fixtures\bills\
│   │   ├── bill_01.ocr.txt
│   │   ├── bill_01.expected.json
│   │   └── bill_01.anonymised.png
│   ├── test_preprocess.py
│   ├── test_mgvcl_parser.py
│   └── test_scoring.py
├── research\ai-researcher\OCR_AND_RECOMMENDATION_RESEARCH.md
├── .streamlit\config.toml
└── requirements.txt
```

---

## 4. Implementation guidance

### 4.1 Model / engine configuration

| Parameter | Value | Why |
|---|---|---|
| Engine | Tesseract 5.x, `--oem 3` (LSTM + legacy available) | Best accuracy with LSTM traineddata |
| Primary language | `eng` | Numeric fields and English labels |
| Secondary language | `guj` (separate pass or `eng+guj` for the label pass) | Gujarati month names/labels only |
| PSM for the full bill | `6` (single uniform block) | Bill is one dense block; avoids auto-layout splitting columns |
| PSM for a label crop | `7` (single line) or `6` | Short label/value regions |
| PSM for orientation | `0` (OSD only) | Detect 90/180/270 rotation before OCR |
| Digit whitelist | `0123456789.,/-` | On numeric crops only |
| Dictionary | `load_system_dawg=0`, `load_freq_dawg=0` on code/number crops | Prevent "word correction" of numbers |
| Image size | shorter side 1800–2200 px | ~300 DPI equivalent |

### 4.2 Preprocessing pipeline (OpenCV)

```python
# src/khoj/ocr/preprocess.py
from __future__ import annotations

import io

import cv2
import numpy as np
from PIL import Image, ImageOps


def decode_image(raw: bytes) -> np.ndarray:
    """Decode uploaded bytes to BGR, honouring EXIF orientation.

    Works for JPG/PNG/TIFF/WEBP. HEIC needs the optional pillow-heif plugin.
    Raises ValueError for unsupported/corrupt input.
    """
    try:
        pil = Image.open(io.BytesIO(raw))
        pil = ImageOps.exif_transpose(pil).convert("RGB")
    except Exception as exc:  # PIL raises several types for bad input
        raise ValueError("Unsupported or corrupt image. Upload JPG, PNG, TIFF or WEBP.") from exc
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def resize_for_ocr(img: np.ndarray, target_min_side: int = 1800, max_side: int = 3500) -> np.ndarray:
    """Upscale small phone photos and cap huge scans."""
    h, w = img.shape[:2]
    scale = target_min_side / min(h, w)
    if scale > 1:
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    h, w = img.shape[:2]
    if max(h, w) > max_side:
        s = max_side / max(h, w)
        img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return img


def estimate_skew_angle(gray: np.ndarray, max_angle: float = 15.0) -> float:
    """Median angle of near-horizontal text lines (degrees)."""
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)
    lines = cv2.HoughLinesP(
        edges, 1, np.pi / 180, threshold=100,
        minLineLength=max(50, gray.shape[1] // 5), maxLineGap=20,
    )
    if lines is None:
        return 0.0
    angles: list[float] = []
    for x1, y1, x2, y2 in lines[:, 0]:
        if x2 == x1:
            continue
        angle = float(np.degrees(np.arctan2(y2 - y1, x2 - x1)))
        if abs(angle) <= max_angle:
            angles.append(angle)
    return float(np.median(angles)) if angles else 0.0


def deskew(gray: np.ndarray) -> tuple[np.ndarray, float]:
    angle = estimate_skew_angle(gray)
    if abs(angle) < 0.3:
        return gray, 0.0
    h, w = gray.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), -angle, 1.0)  # rotate opposite to line tilt
    rotated = cv2.warpAffine(
        gray, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
    )
    return rotated, angle


def preprocess_for_tesseract(
    img_bgr: np.ndarray, binarize: bool = True
) -> tuple[np.ndarray, float]:
    """Grayscale -> resize -> deskew -> CLAHE -> light denoise -> optional threshold.

    Returns (prepared_image, detected_skew_degrees).
    Keep `binarize=False` as an A/B variant: Tesseract's internal Otsu/Sauvola
    sometimes beats an aggressive external threshold.
    """
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    gray = resize_for_ocr(gray)
    gray, angle = deskew(gray)

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    gray = clahe.apply(gray)

    # Edge-preserving denoise; a Gaussian blur would eat thin digit strokes.
    gray = cv2.bilateralFilter(gray, 5, 50, 50)

    if not binarize:
        return gray, angle

    # Adaptive threshold tolerates the uneven lighting of phone photos.
    bw = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 41, 15
    )
    bw = cv2.medianBlur(bw, 3)  # remove salt noise
    bw = cv2.copyMakeBorder(bw, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    return bw, angle


def order_points(pts: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]   # top-left
    rect[2] = pts[np.argmax(s)]   # bottom-right
    d = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(d)]   # top-right
    rect[3] = pts[np.argmax(d)]   # bottom-left
    return rect


def four_point_transform(img: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """Perspective-correct a photographed page given 4 corner points."""
    rect = order_points(pts.reshape(4, 2))
    tl, tr, br, bl = rect
    width = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    height = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    if width < 50 or height < 50:
        return img
    dst = np.array(
        [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]],
        dtype="float32",
    )
    matrix = cv2.getPerspectiveTransform(rect, dst)
    return cv2.warpPerspective(img, matrix, (width, height))


def find_document_contour(img_bgr: np.ndarray) -> np.ndarray | None:
    """Return 4 corner points of the page, or None if no confident page is found."""
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(gray, 75, 200)
    edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    largest = max(contours, key=cv2.contourArea)
    if cv2.contourArea(largest) < 0.25 * img_bgr.shape[0] * img_bgr.shape[1]:
        return None
    peri = cv2.arcLength(largest, True)
    approx = cv2.approxPolyDP(largest, 0.02 * peri, True)
    return approx if len(approx) == 4 else None
```

**Tuning discipline:** keep `binarize=True/False`, `psm`, and resize target as parameters, and A/B them on the labelled bill set (§9). Do not tune by vibes on one bill.

### 4.3 OCR engine wrapper with confidence

```python
# src/khoj/ocr/types.py
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Word:
    text: str
    conf: float          # 0..1
    left: int
    top: int
    width: int
    height: int
    line_num: int


@dataclass
class OcrResult:
    text: str
    words: list[Word] = field(default_factory=list)
    mean_conf: float = 0.0
```

```python
# src/khoj/ocr/engine.py
from __future__ import annotations

import os
import re

import numpy as np
import pytesseract
from pytesseract import Output

from .types import OcrResult, Word

TESSERACT_CMD = os.getenv(
    "TESSERACT_CMD", r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)
pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD


def _group_lines(data: dict) -> list[str]:
    """Rebuild reading-order lines from image_to_data output."""
    lines: dict[tuple[int, int, int], list[str]] = {}
    for i, txt in enumerate(data["text"]):
        txt = (txt or "").strip()
        if not txt:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append(txt)
    return [" ".join(words) for _, words in sorted(lines.items())]


def run_tesseract(
    img: np.ndarray,
    lang: str = "eng",
    psm: int = 6,
    whitelist: str | None = None,
    disable_dawg: bool = False,
) -> OcrResult:
    """Single OCR pass; returns text, word boxes and mean confidence."""
    config = f"--oem 3 --psm {psm}"
    if whitelist:
        config += f" -c tessedit_char_whitelist={whitelist}"
    if disable_dawg:
        config += " -c load_system_dawg=0 -c load_freq_dawg=0"

    data = pytesseract.image_to_data(
        img, lang=lang, config=config, output_type=Output.DICT
    )

    words: list[Word] = []
    for i, txt in enumerate(data["text"]):
        txt = (txt or "").strip()
        if not txt:
            continue
        try:
            conf = float(data["conf"][i]) / 100.0
        except (TypeError, ValueError):
            continue
        if conf < 0:
            continue
        words.append(
            Word(
                text=txt,
                conf=conf,
                left=data["left"][i],
                top=data["top"][i],
                width=data["width"][i],
                height=data["height"][i],
                line_num=data["line_num"][i],
            )
        )

    text = "\n".join(_group_lines(data))
    mean_conf = sum(w.conf for w in words) / len(words) if words else 0.0
    return OcrResult(text=text, words=words, mean_conf=mean_conf)


def detect_rotation(img: np.ndarray) -> int:
    """Return degrees to rotate clockwise (0/90/180/270) using OSD.

    OSD needs `osd.traineddata`. Verify the sign on your own fixtures:
    Tesseract reports the rotation needed to make the page upright.
    """
    try:
        osd = pytesseract.image_to_osd(img)
    except pytesseract.TesseractError:
        return 0
    match = re.search(r"Rotate: (\d+)", osd)
    return int(match.group(1)) % 360 if match else 0
```

**Language strategy:** run the `eng` pass for the fields. If the bill is Gujarati-heavy, run a second `eng+guj` pass and use it only for month/label hints. Keep the two texts separate; do not merge digits from both passes.

### 4.4 From OCR text to fields (parser design)

The parser is a **label-anchored, line-based template parser**, not a general NLP model.

1. Split OCR text into lines.
2. For each field, search for English and Gujarati aliases.
3. Take numeric candidates from the same line, then the next line.
4. Validate the candidate with a field-specific range check.
5. Keep the best candidate by alias-match × proximity × OCR confidence.
6. Record the evidence (raw line, value, confidence) for the UI.

```python
# src/khoj/extraction/mgvcl.py
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from ..ocr.types import Word
from .schema import FieldEvidence, MGVCLBill
from .validate import Issue, validate_bill

GUJARATI_DIGITS = str.maketrans("૦૧૨૩૪૫૬૭૮૯", "0123456789")

# Applied ONLY to numeric captures, never to whole words.
DIGIT_CONFUSIONS = str.maketrans(
    {"O": "0", "o": "0", "Q": "0", "D": "0", "l": "1", "I": "1", "|": "1",
     "S": "5", "s": "5", "B": "8", "Z": "2", "z": "2", "g": "9"}
)

NUM_TOKEN = re.compile(r"[0-9OoQDISlZzg૦-૯][0-9OoQDISlZzg૦-૯,.\s]{0,14}")

MONTHS_GU = {
    "જાન્યુઆરી": 1, "ફેબ્રુઆરી": 2, "માર્ચ": 3, "એપ્રિલ": 4,
    "મે": 5, "જૂન": 6, "જુલાઈ": 7, "ઓગસ્ટ": 8,
    "સપ્ટેમ્બર": 9, "ઓક્ટોબર": 10, "નવેમ્બર": 11, "ડિસેમ્બર": 12,
}
MONTHS_EN = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


def parse_number(token: str) -> float | None:
    """'1,23,456.78' -> 123456.78; 'O8S' -> 85; '૧૨૩' -> 123."""
    cleaned = token.translate(GUJARATI_DIGITS).translate(DIGIT_CONFUSIONS)
    cleaned = re.sub(r"[^\d.]", "", cleaned)
    if not cleaned or cleaned == ".":
        return None
    if cleaned.count(".") > 1:  # keep the last dot as the decimal separator
        head, _, tail = cleaned.rpartition(".")
        cleaned = head.replace(".", "") + "." + tail
    try:
        return float(cleaned)
    except ValueError:
        return None


def numeric_candidates(line: str) -> list[float]:
    values: list[float] = []
    for token in NUM_TOKEN.findall(line):
        value = parse_number(token)
        if value is not None:
            values.append(value)
    return values


@dataclass(frozen=True)
class FieldSpec:
    key: str
    aliases: list[str]
    validator: Callable[[float], bool]


FIELD_SPECS: list[FieldSpec] = [
    FieldSpec(
        "units_consumed_kwh",
        [r"units?\s*consumed", r"units?", r"યુનિટ", r"વપરાશ"],
        lambda v: 0 < v <= 5000,
    ),
    FieldSpec(
        "sanctioned_load_kw",
        [r"sanctioned\s*load", r"સેંક્શન", r"લોડ"],
        lambda v: 0.5 <= v <= 25,
    ),
    FieldSpec(
        "fixed_charges_inr",
        [r"fixed\s*charges?", r"નિયત", r"ફિક્સ"],
        lambda v: 0 <= v <= 5000,
    ),
    FieldSpec(
        "fppfa_inr",
        [r"fpp?a[sf]?a?", r"fpppa", r"એફ\.?પી\.?પી\.?પી\.?એ"],
        lambda v: -5000 <= v <= 5000,  # FPPPA can be a credit
    ),
    FieldSpec(
        "total_bill_inr",
        [r"total\s*(?:bill|amount|payable)", r"કુલ"],
        lambda v: 0 < v <= 100000,
    ),
]


def _alias_score(line: str, alias: str) -> float:
    return 1.0 if re.search(alias, line, flags=re.IGNORECASE) else 0.0


def _find_numeric_field(
    lines: list[str], spec: FieldSpec
) -> tuple[float | None, int, float]:
    """Return (value, line_index, match_score). Same line beats next line."""
    best: tuple[float | None, int, float] = (None, -1, 0.0)
    for i, line in enumerate(lines):
        alias_hit = max((_alias_score(line, a) for a in spec.aliases), default=0.0)
        if alias_hit == 0:
            continue
        window = [line] + ([lines[i + 1]] if i + 1 < len(lines) else [])
        for offset, candidate_line in enumerate(window):
            for value in numeric_candidates(candidate_line):
                if not spec.validator(value):
                    continue
                score = alias_hit * (1.0 if offset == 0 else 0.6)
                if score > best[2]:
                    best = (value, i, score)
    return best


def find_billing_month(lines: list[str]) -> str | None:
    """Return 'YYYY-MM' from English or Gujarati month text, if a year is present."""
    joined = " ".join(lines)
    year_match = re.search(r"(20\d{2})", joined)
    if not year_match:
        return None
    year = int(year_match.group(1))
    lowered = joined.lower()
    for name, month in MONTHS_GU.items():
        if name in joined:
            return f"{year:04d}-{month:02d}"
    for name, month in MONTHS_EN.items():
        if re.search(rf"\b{name}", lowered):
            return f"{year:04d}-{month:02d}"
    return None


def find_consumer_number(lines: list[str]) -> str | None:
    for line in lines:
        if re.search(r"consumer|ગ્રાહક", line, flags=re.IGNORECASE):
            digits = re.sub(r"\D", "", line.translate(GUJARATI_DIGITS))
            if 8 <= len(digits) <= 14:
                return digits
    return None


def _line_conf(words: list[Word], line: str) -> float:
    """Mean OCR confidence of words that appear in this line."""
    line_words = set(line.split())
    confs = [w.conf for w in words if w.text in line_words]
    return sum(confs) / len(confs) if confs else 0.0


def parse_bill(
    text: str, words: list[Word]
) -> tuple[MGVCLBill, list[Issue]]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    values: dict[str, object] = {}
    evidence: dict[str, FieldEvidence] = {}

    for spec in FIELD_SPECS:
        value, line_idx, match_score = _find_numeric_field(lines, spec)
        values[spec.key] = value
        if value is not None:
            raw = lines[line_idx]
            evidence[spec.key] = FieldEvidence(
                value=value,
                raw=raw,
                ocr_conf=_line_conf(words, raw),
                match_score=match_score,
            )

    values["billing_month"] = find_billing_month(lines)
    values["consumer_number"] = find_consumer_number(lines)

    bill = MGVCLBill(**values, evidence=evidence)  # type: ignore[arg-type]
    issues = validate_bill(bill, prev=None)
    attach_confidence(bill, issues)
    return bill, issues


REQUIRED_FIELDS = ("units_consumed_kwh", "sanctioned_load_kw", "billing_month")


def attach_confidence(bill: MGVCLBill, issues: list[Issue]) -> None:
    """field_conf = 0.5*OCR + 0.3*match + 0.2*validation; bill_conf = min(required)."""
    error_fields = {i.field for i in issues if i.severity == "error"}
    for key, ev in bill.evidence.items():
        validated = 0.0 if key in error_fields else 1.0
        ocr = ev.ocr_conf if ev.ocr_conf > 0 else 0.6  # line-level fallback
        ev.confidence = round(0.5 * ocr + 0.3 * ev.match_score + 0.2 * validated, 3)

    required = [bill.evidence[k].confidence for k in REQUIRED_FIELDS if k in bill.evidence]
    bill.overall_confidence = min(required) if required else 0.0


def confidence_status(conf: float) -> str:
    if conf >= 0.80:
        return "green"   # pre-filled, still requires one user confirmation
    if conf >= 0.55:
        return "amber"   # review this field
    return "red"         # manual entry recommended
```

### 4.5 Pydantic schema

```python
# src/khoj/extraction/schema.py
from __future__ import annotations

import re
from datetime import date

from pydantic import BaseModel, Field, field_validator


class SlabLine(BaseModel):
    from_kwh: float | None = None
    to_kwh: float | None = None
    units_kwh: float | None = None
    rate_inr: float | None = None
    amount_inr: float | None = None


class FieldEvidence(BaseModel):
    value: float | str | None = None
    raw: str = ""
    ocr_conf: float = 0.0
    match_score: float = 0.0
    confidence: float = 0.0
    bbox: tuple[int, int, int, int] | None = None


class MGVCLBill(BaseModel):
    consumer_number: str | None = None
    billing_month: str | None = None          # "YYYY-MM"
    bill_date: date | None = None
    due_date: date | None = None
    units_consumed_kwh: float | None = None
    sanctioned_load_kw: float | None = None
    tariff_category: str | None = None        # e.g. "LT-1 Residential (RGP)"
    slabs: list[SlabLine] = Field(default_factory=list)
    fixed_charges_inr: float | None = None
    fppfa_inr: float | None = None            # may be negative (credit)
    electricity_duty_inr: float | None = None
    total_bill_inr: float | None = None
    meter_number: str | None = None
    evidence: dict[str, FieldEvidence] = Field(default_factory=dict)
    overall_confidence: float = 0.0
    user_confirmed: bool = False

    @field_validator("consumer_number")
    @classmethod
    def _consumer_number_digits(cls, v: str | None) -> str | None:
        if v is None:
            return v
        digits = re.sub(r"\D", "", v)
        if not 8 <= len(digits) <= 14:
            raise ValueError("consumer number should contain 8-14 digits")
        return digits

    @field_validator("billing_month")
    @classmethod
    def _billing_month_format(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", v):
            raise ValueError("billing_month must be YYYY-MM")
        return v

    @field_validator("units_consumed_kwh")
    @classmethod
    def _units_range(cls, v: float | None) -> float | None:
        if v is not None and not 0 <= v <= 5000:
            raise ValueError("units outside residential range")
        return v
```

### 4.6 Validation rules

```python
# src/khoj/extraction/validate.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .schema import MGVCLBill
from .tariff import TariffConfig


@dataclass
class Issue:
    field: str
    severity: Literal["error", "warning", "info"]
    message: str


def validate_bill(
    bill: MGVCLBill,
    prev: MGVCLBill | None,
    tariff: TariffConfig | None = None,
) -> list[Issue]:
    issues: list[Issue] = []

    def err(field: str, msg: str) -> None:
        issues.append(Issue(field, "error", msg))

    def warn(field: str, msg: str) -> None:
        issues.append(Issue(field, "warning", msg))

    # 1. Required / range checks
    if bill.units_consumed_kwh is None:
        err("units_consumed_kwh", "Units consumed not found.")
    elif not 0 < bill.units_consumed_kwh <= 5000:
        err("units_consumed_kwh", f"Units {bill.units_consumed_kwh} outside 0-5000 kWh.")

    if bill.sanctioned_load_kw is None:
        warn("sanctioned_load_kw", "Sanctioned load not found; inverter/roof checks will be weaker.")
    elif not 0.5 <= bill.sanctioned_load_kw <= 25:
        err("sanctioned_load_kw", "Sanctioned load outside 0.5-25 kW.")

    if bill.billing_month is None:
        warn("billing_month", "Billing month not found; pick it manually.")

    # 2. Internal consistency: slab units vs total units
    if bill.slabs and bill.units_consumed_kwh is not None:
        slab_total = sum(s.units_kwh or 0 for s in bill.slabs)
        if slab_total and abs(slab_total - bill.units_consumed_kwh) > 2:
            warn("slabs", f"Slab units sum to {slab_total:.0f}, bill says {bill.units_consumed_kwh:.0f}.")

    # 3. Fixed charge vs sanctioned load (tariff config is versioned, not hardcoded)
    if tariff and bill.fixed_charges_inr is not None and bill.sanctioned_load_kw is not None:
        expected = tariff.fixed_charge_inr(bill.sanctioned_load_kw)
        if abs(expected - bill.fixed_charges_inr) > max(10.0, 0.05 * expected):
            warn(
                "fixed_charges_inr",
                f"Fixed charge ₹{bill.fixed_charges_inr:.0f} differs from tariff expectation ₹{expected:.0f}.",
            )

    # 4. Total vs printed components (energy charge is often not parsed in v1)
    if (
        bill.total_bill_inr is not None
        and bill.fixed_charges_inr is not None
        and bill.units_consumed_kwh is not None
    ):
        components = (
            bill.fixed_charges_inr
            + (bill.fppfa_inr or 0)
            + (bill.electricity_duty_inr or 0)
        )
        if components > 0 and bill.total_bill_inr < components * 0.5:
            warn("total_bill_inr", "Total is far below its printed components; a field may be misread.")

    # 5. Month-over-month sanity
    if prev and prev.units_consumed_kwh and bill.units_consumed_kwh:
        ratio = bill.units_consumed_kwh / prev.units_consumed_kwh
        if not 0.25 <= ratio <= 4.0:
            warn(
                "units_consumed_kwh",
                f"Units are {ratio:.1f}x last month's; confirm this is not an OCR error.",
            )
    if prev and prev.billing_month and bill.billing_month and bill.billing_month <= prev.billing_month:
        warn("billing_month", "Billing month is not after the previous bill.")

    return issues
```

```python
# src/khoj/extraction/tariff.py
from __future__ import annotations

from pydantic import BaseModel, Field


class TariffConfig(BaseModel):
    """Versioned Gujarat residential tariff.

    Fill from the current GERC order / an actual MGVCL bill.
    Third-party calculators disagree on rates, duty and FPPAS; do not copy them.
    """

    effective_from: str
    slab_rates: list[tuple[float, float | None, float]] = Field(
        default_factory=list, description="(from_kwh, to_kwh or None, rate_inr)"
    )
    fixed_charge_bands: list[tuple[float, float]] = Field(
        default_factory=list, description="(load_upto_kw, fixed_charge_inr)"
    )
    duty_pct: float = 0.10

    def fixed_charge_inr(self, load_kw: float) -> float:
        for upto, amount in self.fixed_charge_bands:
            if load_kw <= upto:
                return amount
        return self.fixed_charge_bands[-1][1] if self.fixed_charge_bands else 0.0
```

### 4.7 Confirmation UX (gate before sizing)

The rule is simple and non-negotiable: **the sizing engine only accepts a bill object with `user_confirmed=True`**, set by a form submit, never by OCR.

```python
# app/pages/1_Bill_Scanner.py
from __future__ import annotations

import hashlib

import streamlit as st

from khoj.extraction.mgvcl import confidence_status, parse_bill
from khoj.ocr.engine import run_tesseract
from khoj.ocr.preprocess import decode_image, preprocess_for_tesseract

st.set_page_config(page_title="MGVCL Bill Scanner", page_icon="⚡", layout="wide")
st.title("⚡ MGVCL bill scanner")
st.caption("Processed on this computer. Your bill is never uploaded to a cloud service.")


@st.cache_data(show_spinner=False, max_entries=8, scope="session")
def ocr_bytes(raw: bytes, lang: str, psm: int) -> dict:
    """Cache OCR by file bytes + config. Returns plain dicts (pickle-safe)."""
    img = decode_image(raw)
    prepared, skew = preprocess_for_tesseract(img)
    result = run_tesseract(prepared, lang=lang, psm=psm)
    return {
        "text": result.text,
        "mean_conf": result.mean_conf,
        "skew": skew,
        "words": [w.__dict__ for w in result.words],
    }


uploaded = st.file_uploader(
    "Upload an MGVCL bill photo or scan",
    type=["jpg", "jpeg", "png", "webp", "tif", "tiff"],
    max_upload_size=15,
)

if uploaded is None:
    st.info("JPG, PNG, WEBP or TIFF. Photograph the bill flat, fill the frame, avoid glare.")
    st.stop()

raw = uploaded.getvalue()
digest = hashlib.sha256(raw).hexdigest()[:12]

left, right = st.columns([1, 1.2])
with left:
    st.image(raw, caption=uploaded.name)

with st.status("Reading the bill…", expanded=True) as status:
    st.write("Preprocessing: resize → deskew → illumination normalisation → threshold")
    ocr = ocr_bytes(raw, "eng", 6)
    st.write(f"OCR complete · mean confidence {ocr['mean_conf']:.0%} · skew {ocr['skew']:+.1f}°")
    bill, issues = parse_bill(ocr["text"], ocr["words"])
    status.update(label="Bill read — check the fields below", state="complete")

if ocr["mean_conf"] < 0.55:
    st.warning("Low OCR confidence. Enter the values manually or upload a sharper photo.")

with right:
    st.subheader("Extracted values")
    if issues:
        for issue in issues:
            (st.error if issue.severity == "error" else st.warning)(f"**{issue.field}** · {issue.message}")

    # Confidence badges
    for key in ("units_consumed_kwh", "sanctioned_load_kw", "fixed_charges_inr", "fppfa_inr"):
        ev = bill.evidence.get(key)
        if ev:
            icon = {"green": "🟢", "amber": "🟠", "red": "🔴"}[confidence_status(ev.confidence)]
            st.markdown(f"{icon} **{key}** · {ev.confidence:.0%} · raw: `{ev.raw[:60]}`")

    manual_mode = st.toggle("Enter values manually", value=bill.units_consumed_kwh is None)

    with st.form("confirm_bill_form"):
        default_units = 0.0 if manual_mode or bill.units_consumed_kwh is None else float(bill.units_consumed_kwh)
        default_load = 0.0 if manual_mode or bill.sanctioned_load_kw is None else float(bill.sanctioned_load_kw)

        units = st.number_input("Units consumed (kWh)", 0.0, 5000.0, default_units, 1.0)
        load = st.number_input("Sanctioned load (kW)", 0.0, 25.0, default_load, 0.5)
        month = st.text_input(
            "Billing month (YYYY-MM)",
            value=bill.billing_month or "",
            placeholder="2026-08",
        )
        fixed = st.number_input(
            "Fixed charges (₹)",
            0.0,
            5000.0,
            float(bill.fixed_charges_inr or 0.0),
            1.0,
        )
        fppfa = st.number_input(
            "FPPFA (₹, can be negative)",
            -5000.0,
            5000.0,
            float(bill.fppfa_inr or 0.0),
            1.0,
        )
        confirmed = st.form_submit_button("Confirm and use for sizing")

    if confirmed:
        if units <= 0:
            st.error("Units must be greater than zero.")
        else:
            st.session_state["confirmed_bill"] = {
                "consumer_number": bill.consumer_number,
                "billing_month": month or None,
                "units_consumed_kwh": units,
                "sanctioned_load_kw": load or None,
                "fixed_charges_inr": fixed or None,
                "fppfa_inr": fppfa or None,
                "source": "manual" if manual_mode else "ocr",
                "ocr_confidence": bill.overall_confidence,
                "file_digest": digest,
                "user_confirmed": True,
            }
            st.success("Bill confirmed. The sizing engine can now use these values.")

with st.expander("Raw OCR text (debug)"):
    st.text(ocr["text"])
```

```python
# src/khoj/state.py
import streamlit as st


def sizing_inputs() -> dict:
    bill = st.session_state.get("confirmed_bill")
    if not bill or not bill.get("user_confirmed"):
        raise RuntimeError("Sizing requires a user-confirmed bill.")
    return bill
```

**Why this UX is safe:** OCR can be wrong in creative ways (a 1 read as 7, a digit dropped). The user sees the original image, the confidence, the raw evidence line, and an editable field; the sizing engine sees only the submitted form. There is no code path from `parse_bill()` to `sizing_inputs()` that bypasses the form.

---

## 4b. AI-systems best practices (adapted to this stack)

### 4b.1 Structured outputs with Pydantic

The schema is the contract between OCR, UI and sizing. Use Pydantic v2, keep every field optional (OCR may fail), and validate ranges rather than trusting the parser.

```python
from pydantic import BaseModel, Field, field_validator
import re

class ConfirmedBill(BaseModel):
    consumer_number: str | None = None
    billing_month: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    units_consumed_kwh: float = Field(gt=0, le=5000)
    sanctioned_load_kw: float | None = Field(default=None, ge=0.5, le=25)
    fixed_charges_inr: float | None = Field(default=None, ge=0)
    fppfa_inr: float | None = None
    user_confirmed: bool

    @field_validator("user_confirmed")
    @classmethod
    def _must_be_confirmed(cls, v: bool) -> bool:
        if not v:
            raise ValueError("bill must be confirmed by the user")
        return v
```

- **Where validation happens:** `parse_bill()` builds a `MGVCLBill`; the form builds a `ConfirmedBill`; the sizing function accepts only `ConfirmedBill`.
- **Retry logic:** there is no LLM to retry. The equivalent is: if a required field is missing or red, do not auto-advance; show the manual form. If a preprocessed OCR pass yields mean confidence < 0.55, optionally retry once with `binarize=False` and `psm=4`, then stop and ask for manual entry. Log only the config and confidence, never the bill text.
- **What to log:** file digest (not filename), OCR config, mean confidence, field confidences, validation issue codes. Never the consumer number or raw OCR text.

### 4b.2 Async-first design

This app is synchronous by nature: Streamlit reruns the script top-to-bottom, and `pytesseract` blocks while the Tesseract subprocess runs.

- **Do not** call `asyncio.run()` inside a Streamlit script to "make OCR async"; Streamlit's script thread already has a running loop in newer versions, and you gain nothing because Tesseract is a subprocess.
- **Do** keep one OCR pass per rerun, cache it by file bytes, and show `st.status` progress. That is the async-equivalent UX: the user sees staged feedback instead of a frozen page.
- **Stream vs await analogy:** stream the *preview* (original image, progress messages) immediately; await the *structured result* (fields) before enabling the confirmation form. Never enable "Confirm" while OCR is running.
- If EasyOCR is ever added, load its `Reader` with `@st.cache_resource` (a model is a resource, not data) and run it with `gpu=False` on CPU-only laptops.
- Avoid background threads for OCR in v1: Streamlit's script-run context is not thread-safe, and a 1–2 s Tesseract call does not justify the complexity.

### 4b.3 Prompt-engineering discipline → OCR-config discipline

There is no prompt, but the same discipline applies to the config surface:

- **System vs user separation:** the fixed template (field specs, aliases, validators, tariff config) is the "system"; the per-image parameters (psm, binarize, lang) are the "user" input. Keep them in separate modules so a UI toggle cannot silently change parsing rules.
- **Few-shot → fixtures:** instead of few-shot examples, keep anonymized OCR-text fixtures with expected JSON. Every parser change runs against them.
- **Explicit limits:** always set `psm`, `lang`, and a resize cap. Never leave OCR unbounded on a 12 MP photo; it wastes seconds and memory.
- **Determinism:** same bytes + same config → same output. Cache on `(sha256(bytes), lang, psm, binarize)`. This makes bug reports reproducible.

### 4b.4 Context-window management → image and text budgeting

- **RAG-style truncation:** the OCR text of one bill is short (< 10 KB), but cap it at e.g. 200 lines before parsing to avoid pathological inputs.
- **ROI cropping:** if the bill template is stable, find the field region by label and OCR only that crop at high resolution. This is the OCR equivalent of reranking: spend resolution where the answer lives.
- **Multi-page:** MGVCL bills may span two pages; OCR page 1 first, and only ask for page 2 if units are missing. Do not concatenate pages blindly (duplicate totals).
- **Image budget:** shorter side 1800–2200 px is the sweet spot; beyond ~3500 px Tesseract slows without accuracy gains.

### 4b.5 Cost and latency budget

| Step | CPU time (laptop) | Cost | Notes |
|---|---|---|---|
| Decode + preprocess | 0.2–0.5 s | ₹0 | OpenCV |
| Tesseract OCR (2000 px page) | 0.5–2 s | ₹0 | Single pass |
| Parsing + validation | < 50 ms | ₹0 | Regex + Pydantic |
| Cached rerun | ~0 s | ₹0 | `st.cache_data` |
| EasyOCR (if ever added) | 5–20 s first, 3–10 s after | ₹0 | PyTorch model load |
| Cloud OCR (rejected) | 1–3 s | ~$1.5/1000 pages | Privacy violation |

- **Caching:** exact-match cache on file bytes + config is enough. A semantic cache is irrelevant here.
- **Cheaper models for sub-tasks:** the OCR equivalent is "use `eng` for digits, `guj` only for labels" instead of a slower bilingual pass over the whole page.
- **Budget:** no API spend; the cost is developer time and user wait. Target < 3 s from upload to populated form on a student laptop.

---

## 5. MGVCL field-extraction schema

### 5.1 Fields

| Field | Key | Type | Typical label (EN / GU) | Validation |
|---|---|---|---|---|
| Consumer number | `consumer_number` | str (8–14 digits) | Consumer No / ગ્રાહક નંબર | digits only, length |
| Billing month | `billing_month` | `YYYY-MM` | Bill Month / બિલ માસ | valid month, monotonic vs previous |
| Bill date | `bill_date` | date | Bill Date | ≤ due date |
| Due date | `due_date` | date | Due Date | ≥ bill date |
| Units consumed | `units_consumed_kwh` | float kWh | Units / યુનિટ | 0 < u ≤ 5000 |
| Sanctioned load | `sanctioned_load_kw` | float kW | Sanctioned Load / સેંક્શન લોડ | 0.5–25 kW |
| Tariff category | `tariff_category` | str | LT-1 / RGP | residential only |
| Slab lines | `slabs[]` | list | Slab / સ્લેબ | sum(units) ≈ units |
| Fixed charges | `fixed_charges_inr` | float ₹ | Fixed Charges / નિયત ચાર્જ | vs load band |
| FPPFA | `fppfa_inr` | float ₹ | FPPFA / એફ.પી.પી.પી.એ | may be negative |
| Electricity duty | `electricity_duty_inr` | float ₹ | Electricity Duty | ≥ 0 |
| Total bill | `total_bill_inr` | float ₹ | Total / કુલ | vs components |
| Meter number | `meter_number` | str | Meter No | optional |

> Verify the exact printed labels, consumer-number length and whether FPPFA can be a credit on real bills before freezing the regex list. The schema is deliberately tolerant; the UI confirmation covers what the parser misses.

### 5.2 Example JSON

```json
{
  "consumer_number": "123456789012",
  "billing_month": "2026-08",
  "bill_date": "2026-08-05",
  "due_date": "2026-08-20",
  "units_consumed_kwh": 312,
  "sanctioned_load_kw": 3.0,
  "tariff_category": "LT-1 Residential (RGP)",
  "slabs": [
    {"from_kwh": 0, "to_kwh": 50, "units_kwh": 50, "rate_inr": 3.05, "amount_inr": 152.5},
    {"from_kwh": 51, "to_kwh": 100, "units_kwh": 50, "rate_inr": 3.50, "amount_inr": 175.0}
  ],
  "fixed_charges_inr": 25.0,
  "fppfa_inr": 78.0,
  "electricity_duty_inr": 42.0,
  "total_bill_inr": 1480.0,
  "meter_number": "M1234567",
  "overall_confidence": 0.82,
  "user_confirmed": true,
  "evidence": {
    "units_consumed_kwh": {
      "value": 312,
      "raw": "Units 312",
      "ocr_conf": 0.91,
      "match_score": 1.0,
      "confidence": 0.88
    }
  }
}
```

The slab rates in this example are illustrative only. The app must populate them from the bill or a versioned tariff config.

### 5.3 Month and digit normalisation

- Gujarati month names: `જાન્યુઆરી` (Jan), `ફેબ્રુઆરી` (Feb), `માર્ચ` (Mar), `એપ્રિલ` (Apr), `મે` (May), `જૂન` (Jun), `જુલાઈ` (Jul), `ઓગસ્ટ` (Aug), `સપ્ટેમ્બર` (Sep), `ઓક્ટોબર` (Oct), `નવેમ્બર` (Nov), `ડિસેમ્બર` (Dec). Verify against an actual bill; MGVCL may print English month names.
- Gujarati digits `૦૧૨૩૪૫૬૭૮૯` map to `0123456789`. Apply this mapping to numeric captures, not to words.

---

## 6. Streamlit integration patterns and pitfalls

### 6.1 Architecture

```text
file_uploader
   │  bytes
   ▼
@st.cache_data  ocr_bytes(bytes, lang, psm)     ← keyed by content + config
   │  OcrResult
   ▼
parse_bill(text, words) → MGVCLBill + issues
   │
   ▼
st.form  (editable fields, confidence badges, original image)
   │  submit
   ▼
st.session_state["confirmed_bill"]  → sizing engine
```

### 6.2 Upload and preview

- `st.file_uploader(..., type=[...], max_upload_size=15)` returns an `UploadedFile`, which is an `io.BytesIO` subclass. Use `getvalue()`; after a `read()` to the end, further reads return nothing (documented behavior).
- Preview with `st.image(raw)`. Keep the original visible next to the form so the user can compare.
- Do not accept PDFs in v1. A multi-page PDF needs rendering (`pypdfium2`) and page selection; a screenshot/JPG of the bill page is enough. Say so explicitly in the error message.
- HEIC (iPhone) needs `pillow-heif`; either add it or tell the user to share as JPG.

### 6.3 Caching OCR results

```python
@st.cache_data(show_spinner=False, max_entries=8, scope="session")
def ocr_bytes(raw: bytes, lang: str, psm: int, binarize: bool = True) -> dict:
    ...
```

- Cache **bytes + config**, never the `UploadedFile` object (its hash/state is not stable).
- Return **plain dicts/lists**, not custom classes or PIL images, to keep `st.cache_data` serialization predictable.
- Use `scope="session"` so one user's bill-derived data is not kept in a shared cache. On a single-user localhost this is belt-and-braces; on any shared deployment it matters.
- Set `max_entries` (memory bound) and consider `ttl=3600`.
- Cache the EasyOCR/Paddle model (if ever added) with `@st.cache_resource`, not `st.cache_data`.

### 6.4 Long-running feedback

Use `st.status` (Streamlit 1.67 supports `type="step"` for a timeline):

```python
with st.status("Reading the bill…", expanded=True) as status:
    st.write("Preprocessing image")
    ...
    st.write("Running OCR")
    ...
    status.update(label="Done", state="complete", expanded=False)
```

Keep the OCR synchronous for one image. Do not spawn threads; Streamlit's script context is not thread-safe, and the work is only a couple of seconds.

### 6.5 Error states

| Condition | Detection | UI response |
|---|---|---|
| Corrupt/unsupported image | `decode_image` raises | `st.error` + accepted formats |
| PDF uploaded | extension | "v1 supports images only; screenshot the bill page" |
| HEIC | extension/mime | "Share as JPG" or install `pillow-heif` |
| Rotated page | OSD `Rotate: 90/180/270` | auto-rotate, show info |
| Blurry/low confidence | `mean_conf < 0.55` | warning + manual entry expanded |
| Not an MGVCL bill | text lacks "MGVCL"/"Madhya Gujarat" | warning, allow manual entry |
| Units missing | parser returns `None` | red field, manual form |
| Cross-field mismatch | validation issues | amber banner with the specific rule |
| Duplicate upload | same SHA-256 | cached result, no reprocessing |

### 6.6 Session state and gating

- `st.session_state` persists across reruns in a tab but is lost on refresh/tab close (documented). Do not treat it as storage.
- `st.file_uploader` state cannot be set programmatically via `st.session_state` (documented limitation). To "start over", delete your own keys and call `st.rerun()`; do not try to clear the uploader.
- Use prefixed widget keys (`bill_units_input`, `panel_budget_input`) to avoid collisions across pages.
- Never store the raw image in session state longer than needed; store only the confirmed numeric bill.

### 6.7 Streamlit pitfalls checklist

1. Every widget interaction reruns the script → cache OCR or it re-runs on every keystroke.
2. `st.cache_data` returns a copy; mutating the result does not update the cache.
3. `st.cache_resource` returns the same object to all sessions; only use it for models/connections, never per-bill data.
4. `use_container_width` is deprecated in recent versions (`width="stretch"` in 1.67). Pin Streamlit or verify the argument on the installed version.
5. Widgets inside `st.form` do not commit until submit; keep the file uploader outside the form.
6. Cached functions can contain `st.` calls in recent versions, but don't put form submission logic inside a cached function.
7. Long OCR blocks the whole script; show `st.status` and keep it to one pass.
8. Uploaded files are limited to 200 MB by default; set `max_upload_size` to something sane (15 MB).
9. `st.image` expects RGB for arrays; if you pass a BGR OpenCV array the bill looks blue. Convert or pass bytes.
10. On Windows, the Tesseract path with spaces must be a raw string and quoted correctly in config.

---

## 7. Panel-technology recommendation engine

### 7.1 The data reality

Phase 1 produced ~20 residential field records. Those records contain irradiance, roof, panel and inverter data. They are enough to:

- calibrate constants (irradiance range, typical roof area, cost bands),
- sanity-check rule outputs,
- run a sensitivity analysis.

They are **not** enough to train a classifier. There is no ground-truth label of "best panel" for each site, only what was installed (selection bias), and 20 rows cannot support four classes with any confidence.

### 7.2 Rule-based vs ML

| Aspect | Rule-based scoring | ML on 20 records |
|---|---|---|
| Explainability | Every factor and weight is visible | Opaque |
| Data need | None (expert weights) | Hundreds of labeled outcomes |
| Overfitting risk | Low | Very high |
| Validation | Constraint checks, sensitivity, expert review | Cannot hold out meaningfully |
| Maintenance | Edit a table | Retrain, reproduce, version |
| **Verdict** | **Ship this** | **Not in v1** |

If the team later collects installed-system outcomes (actual generation, customer satisfaction), revisit a simple model (logistic regression / small decision tree) with proper cross-validation. Until then, do not train on the 20 rows.

### 7.3 Inputs that actually matter

| Input | Why it matters | Source |
|---|---|---|
| Monthly units (kWh) | Sizes the system and the target offset | Confirmed bill |
| Usable roof area (m²) | Hard physical constraint; often the binding one | Phase 1 field record |
| Shading (none/light/moderate/heavy) | Bifacial backside gain collapses; all techs lose yield | Site survey |
| Roof surface / albedo | Bifacial only benefits from a reflective, elevated mount | Site survey |
| Budget (₹) | Eliminates premium tech if binding | User |
| Target offset (%) | Changes required kWp | User |
| Irradiance (kWh/m²/day) | Site-specific yield | Phase 1 measurement |
| Mounting (flush/elevated) | Bifacial needs tilt/height | Site survey |

### 7.4 Scoring matrix

Each factor produces a 0–1 score; the match percentage is the weighted sum.

| Factor | Weight | Score logic |
|---|---|---|
| Roof-area fit | 0.25 | 1 if required area ≤ 80% of roof; else usable/required |
| Budget fit | 0.20 | 1 if estimated cost ≤ budget; else budget/cost |
| Shading | 0.15 | none 1.0, light 0.8, moderate 0.55, heavy 0.25; bifacial ×0.6 in moderate/heavy |
| Albedo / mounting | 0.10 | non-bifacial neutral 0.7; bifacial 0.3 flush, `0.3 + albedo` elevated |
| Temperature | 0.10 | lower \|temp coefficient\| scores higher |
| Degradation | 0.10 | lower annual degradation scores higher |
| Target offset | 0.10 | achievable kWp / target kWp |

### 7.5 Code

```python
# src/khoj/recommend/panels.py
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PanelTech:
    key: str
    name: str
    efficiency: float              # 0-1, module efficiency
    cost_per_wp_inr: float         # installed system cost
    degradation_pct_per_year: float
    temp_coeff_per_c: float        # negative, e.g. -0.0030
    bifacial: bool
    shade_tolerance: float         # 0-1, qualitative


# Values are placeholders for the team to replace with datasheets / quotes.
PANELS: dict[str, PanelTech] = {
    "mono_perc": PanelTech("mono_perc", "Mono PERC", 0.210, 28, 0.55, -0.0035, False, 0.55),
    "topcon":    PanelTech("topcon", "TOPCon", 0.225, 32, 0.40, -0.0030, False, 0.75),
    "poly":      PanelTech("poly", "Polycrystalline", 0.170, 22, 0.70, -0.0040, False, 0.65),
    "bifacial":  PanelTech("bifacial", "Bifacial TOPCon", 0.230, 36, 0.40, -0.0030, True, 0.50),
}
```

```python
# src/khoj/recommend/scoring.py
from __future__ import annotations

from dataclasses import dataclass

from .panels import PANELS, PanelTech

WEIGHTS = {
    "area": 0.25,
    "budget": 0.20,
    "shading": 0.15,
    "albedo": 0.10,
    "temperature": 0.10,
    "degradation": 0.10,
    "offset": 0.10,
}


@dataclass(frozen=True)
class SiteInputs:
    monthly_units_kwh: float
    roof_area_m2: float
    albedo: float                 # 0-1
    shading: str                 # none | light | moderate | heavy
    budget_inr: float
    target_offset_pct: float     # 0-1
    irradiance_kwh_m2_day: float # from Phase-1 field record
    mounting: str                # flush | elevated


@dataclass(frozen=True)
class PanelRecommendation:
    tech: PanelTech
    match_pct: float
    factor_scores: dict[str, float]
    estimated_cost_inr: float
    required_area_m2: float


def _clip01(value: float) -> float:
    return max(0.0, min(1.0, value))


def required_kwp(inp: SiteInputs, performance_ratio: float = 0.78) -> float:
    """kWp needed to offset target_offset_pct of monthly consumption."""
    daily_target_kwh = inp.monthly_units_kwh * 12 / 365 * inp.target_offset_pct
    return daily_target_kwh / max(inp.irradiance_kwh_m2_day * performance_ratio, 0.1)


def score_tech(tech: PanelTech, inp: SiteInputs) -> PanelRecommendation:
    kwp = required_kwp(inp)
    usable_area = inp.roof_area_m2 * 0.8
    required_area = kwp / tech.efficiency
    estimated_cost = kwp * 1000 * tech.cost_per_wp_inr

    area = _clip01(usable_area / required_area) if required_area > 0 else 0.0
    budget = _clip01(inp.budget_inr / estimated_cost) if estimated_cost > 0 else 0.0

    shade_base = {"none": 1.0, "light": 0.8, "moderate": 0.55, "heavy": 0.25}
    shading = shade_base.get(inp.shading, 0.5)
    if tech.bifacial and inp.shading in {"moderate", "heavy"}:
        shading *= 0.6

    if not tech.bifacial:
        albedo = 0.7
    elif inp.mounting == "elevated":
        albedo = _clip01(0.3 + inp.albedo)
    else:
        albedo = 0.3

    temperature = _clip01((tech.temp_coeff_per_c + 0.005) / 0.002)
    degradation = _clip01(1 - (tech.degradation_pct_per_year - 0.3) / 0.5)

    achievable_kwp = min(
        kwp,
        usable_area * tech.efficiency,
        inp.budget_inr / (tech.cost_per_wp_inr * 1000),
    )
    offset = _clip01(achievable_kwp / kwp) if kwp > 0 else 0.0

    factor_scores = {
        "area": area,
        "budget": budget,
        "shading": shading,
        "albedo": albedo,
        "temperature": temperature,
        "degradation": degradation,
        "offset": offset,
    }
    match = sum(WEIGHTS[k] * v for k, v in factor_scores.items()) * 100
    return PanelRecommendation(
        tech=tech,
        match_pct=round(match, 1),
        factor_scores=factor_scores,
        estimated_cost_inr=round(estimated_cost),
        required_area_m2=round(required_area, 1),
    )


def recommend(inp: SiteInputs) -> list[PanelRecommendation]:
    results = [score_tech(tech, inp) for tech in PANELS.values()]
    return sorted(results, key=lambda r: r.match_pct, reverse=True)
```

### 7.6 Explanation UI

```python
# app/pages/2_Panel_Advisor.py
import streamlit as st

from khoj.recommend.scoring import SiteInputs, recommend, required_kwp

st.title("Panel technology advisor")

with st.form("site_inputs"):
    units = st.number_input("Monthly units (kWh)", 0.0, 5000.0, 300.0, 10.0)
    roof = st.number_input("Usable roof area (m²)", 5.0, 500.0, 30.0, 1.0)
    albedo = st.slider("Roof albedo (0.2 dark, 0.8 white)", 0.1, 0.9, 0.3, 0.05)
    shading = st.selectbox("Shading", ["none", "light", "moderate", "heavy"], index=1)
    budget = st.number_input("Budget (₹)", 10000.0, 10000000.0, 200000.0, 10000.0)
    offset = st.slider("Target offset", 0.3, 1.0, 0.8, 0.05)
    irradiance = st.number_input(
        "Irradiance (kWh/m²/day) — from Phase-1 field data",
        3.0, 8.0, 5.5, 0.1,
    )
    mounting = st.selectbox("Mounting", ["flush", "elevated"])
    submitted = st.form_submit_button("Recommend")

if submitted:
    inputs = SiteInputs(
        monthly_units_kwh=units,
        roof_area_m2=roof,
        albedo=albedo,
        shading=shading,
        budget_inr=budget,
        target_offset_pct=offset,
        irradiance_kwh_m2_day=irradiance,
        mounting=mounting,
    )
    ranked = recommend(inputs)
    best, runner_up = ranked[0], ranked[1]

    st.metric("Recommended", best.tech.name, f"{best.match_pct:.0f}% match")
    st.progress(best.match_pct / 100)
    st.caption(
        f"Needs ≈ {best.required_area_m2} m² · estimated ₹{best.estimated_cost_inr:,} · "
        f"target ≈ {required_kwp(inputs):.1f} kWp"
    )

    st.dataframe(
        [
            {
                "Panel": r.tech.name,
                "Match %": r.match_pct,
                "Area needed (m²)": r.required_area_m2,
                "Est. cost (₹)": r.estimated_cost_inr,
            }
            for r in ranked
        ],
        hide_index=True,
    )

    with st.expander("Why this recommendation?", expanded=True):
        st.markdown(
            f"- **Roof-area fit:** {best.factor_scores['area']:.0%} "
            f"({best.required_area_m2} m² needed vs {roof * 0.8:.1f} m² usable)."
        )
        st.markdown(f"- **Budget fit:** {best.factor_scores['budget']:.0%}.")
        st.markdown(f"- **Shading:** {best.factor_scores['shading']:.0%} at '{shading}'.")
        st.markdown(f"- **Runner-up:** {runner_up.tech.name} at {runner_up.match_pct:.0f}%.")
        weakest = min(best.factor_scores, key=best.factor_scores.get)
        st.markdown(f"- **Weakest factor:** {weakest} ({best.factor_scores[weakest]:.0%}).")

    st.warning(
        "This is decision support, not a final design. Confirm panel availability, "
        "structure, inverter compatibility and net-metering with an installer."
    )
```

### 7.7 How to use the 20 records

1. **Calibrate, don't train.** Compute the actual irradiance range, roof-area distribution and budget range from the 20 records; set defaults from the medians.
2. **Hold-out sanity check.** Split 15/5. Tune weights on 15, check that the top pick on the 5 held-out sites still satisfies the hard constraints (area ≤ roof, cost ≤ budget). If it flips, the weights are too sensitive.
3. **Sensitivity analysis.** Perturb each weight by ±20% and count how often the top pick changes. A robust recommendation should not flip on small weight changes.
4. **Expert review.** Show the factor table for 5 sites to a solar installer/professor and ask whether the ranking is plausible. Record disagreements.
5. **Never fit to "what was installed".** That is a choice, not an outcome; using it as a label would just reproduce past sales bias.

---

## 8. Security and privacy

### 8.1 Threat model

A bill contains: name, address, consumer number, meter number, sanctioned load, monthly usage and payment amounts. Leakage vectors in a student project: cloud OCR uploads, debug logs, cached files, git commits, screenshots in reports, and a shared Streamlit deployment.

### 8.2 Controls (v1)

| Control | Implementation |
|---|---|
| Local-only processing | No network calls in the OCR path; Tesseract runs on the machine |
| No cloud upload | Do not add OCR APIs; add a test that blocks `requests.post` in the OCR module |
| No raw-image persistence | Process `bytes` in memory; never write the bill to disk by default |
| Session-scoped cache | `@st.cache_data(scope="session")`; no `persist=True` |
| Telemetry off | `.streamlit/config.toml`: `[browser] gatherUsageStats = false` |
| Redacted logging | Log SHA-256 digest, config, confidence; never consumer number or OCR text |
| Private fixtures | Anonymize/redact sample bills; store under `data/private/` and `.gitignore` it |
| Report output | Include sizing results, not the bill image; redact the consumer number if shown |
| Consent for history | If saving bills is added, encrypt extracted fields (Fernet) with a key from the OS keyring and provide "delete all data" |

`.streamlit/config.toml`:

```toml
[browser]
gatherUsageStats = false

[server]
headless = true
```

### 8.3 Deployment warning

`streamlit run` on `localhost` is local. Deploying to Streamlit Community Cloud or any shared server is **not** local: uploaded bills leave the user's machine and may be visible to the platform. For real bills, keep the app on the user's laptop. If a hosted demo is required, use synthetic bills only.

### 8.4 If storage is ever added

```python
# sketch: encrypt only confirmed fields, never the image
from cryptography.fernet import Fernet
import keyring

def get_fernet() -> Fernet:
    key = keyring.get_password("khoj", "bill-key")
    if key is None:
        key = Fernet.generate_key().decode()
        keyring.set_password("khoj", "bill-key", key)
    return Fernet(key.encode())
```

Store `{"billing_month": ..., "units_consumed_kwh": ...}` encrypted; no address, no consumer number unless the user explicitly asks for it.

---

## 9. Evaluation plan

### 9.1 Labelled bill set

Collect 10–15 MGVCL bills (with consent), anonymize them, and hand-label the fields:

```text
tests/fixtures/bills/
  bill_01.anonymised.png
  bill_01.ocr.txt          # saved OCR output, so parser tests need no Tesseract
  bill_01.expected.json    # {"units_consumed_kwh": 312, "sanctioned_load_kw": 3.0, ...}
```

### 9.2 Metrics

| Metric | Definition | Target |
|---|---|---|
| Field exact match | After normalisation, same value (±1 kWh / ±₹1) | ≥ 80% for units on legible bills |
| Character error rate | Levenshtein on the full OCR text | Track, no hard target |
| Confirmation rate | % of bills where the user accepts without editing | Track |
| Time to confirm | Upload → form submit | < 60 s |
| OCR latency | Preprocess + OCR | < 3 s |
| Gate integrity | Unconfirmed bill reaching sizing | **0 occurrences** |
| Network calls in OCR path | Monkeypatched socket/requests | **0** |

### 9.3 Confidence calibration

Bucket fields by predicted confidence (0–0.2, 0.2–0.4, …) and compute the error rate per bucket. If the 0.8+ bucket still has > 10% errors, the confidence formula is overconfident; adjust the weights (OCR vs match vs validation) rather than lowering the threshold silently.

### 9.4 A/B variants

- `binarize=True` vs `False`
- `psm=6` vs `4` vs `11`
- resize 1500 vs 2000 vs 2500 px
- `eng` vs `eng+guj`

Pick the configuration with the best units-field accuracy, then the best mean confidence, then the fastest.

---

## 10. Consolidated pitfalls

### OCR / image
1. Low resolution → unreadable digits. Resize to ~1800–2200 px shorter side.
2. Skew → merged lines. Deskew with Hough lines.
3. Glare/shadows → threshold artifacts. CLAHE + adaptive threshold; ask for a better photo if confidence is low.
4. `eng+guj` degrades digits → separate passes.
5. Dictionary "correction" of numbers → disable DAWG on numeric crops.
6. Table layout is not preserved → label-anchored parsing, not row/column assumptions.
7. Double OCR calls → one `image_to_data` pass.
8. Non-ASCII Windows paths → decode bytes, not `cv2.imread`.
9. Rotated phone photos → OSD pass first.
10. Alpha/inverted images → convert to grayscale on white.

### Parsing / validation
11. A plausible number in the wrong field (e.g. total bill read as units) → field-specific range validators + label proximity.
12. Slab sums not equal to units → warning, not silent acceptance.
13. FPPFA can be negative → allow credits.
14. Billing month in Gujarati → month map + manual fallback.
15. Consumer number with spaces → strip non-digits.
16. Month-over-month outliers → flag, don't block.

### Streamlit
17. OCR re-runs on every widget change → cache by bytes.
18. `st.cache_resource` used for per-user data → leak between sessions.
19. File uploader inside a form → no rerun until submit; keep it outside.
20. Trying to clear the uploader via session state → not allowed; rerun instead.
21. `use_container_width` deprecation → pin version or use `width="stretch"`.
22. Background threads with Streamlit context → avoid in v1.
23. Session state as storage → lost on refresh; export confirmed data if needed.

### Recommendation engine
24. Training on 20 unlabeled rows → overfit and unexplainable.
25. Using "installed panel" as a label → selection bias.
26. Bifacial recommended on a shaded flush roof → the albedo/shading factors must dominate the premium.
27. Hardcoded tariff/cost numbers from blogs → versioned config from official sources.
28. Explaining only the winner → show the runner-up and the weakest factor too.

### Privacy
29. Cloud OCR "just for testing" → never with real bills.
30. Logging raw OCR text → redact.
31. Committing bill images → `.gitignore` + anonymized fixtures.
32. Hosted demo with real data → synthetic bills only.

---

## 11. Build order for the student team

Assumes 3–4 students, part-time, 4 weeks. Each step has a definition of done (DoD).

### Week 1 — OCR foundation
1. **Environment:** install Tesseract (eng+guj+osd), create venv, pin `requirements.txt`. DoD: `tesseract --list-langs` shows `eng`, `guj`, `osd`; a hello-world OCR script runs.
2. **Fixtures:** collect 10–15 bills with consent, anonymize, save expected JSON. DoD: `tests/fixtures/bills/` has at least 8 samples with labels.
3. **Preprocessing module:** `decode_image`, resize, deskew, CLAHE, threshold + a debug notebook that shows before/after. DoD: one bill visibly straightened and readable.
4. **Eval harness:** a script that runs OCR on the fixtures and prints per-field accuracy. DoD: numbers for units/load/fixed on the initial set.

### Week 2 — Extraction and validation
5. **OCR wrapper:** `run_tesseract` with word boxes + confidence. DoD: unit test on a fixture returns text and `mean_conf`.
6. **Parser:** units, sanctioned load, fixed charges, FPPFA, billing month, consumer number. DoD: ≥ 80% units accuracy on the fixture set (or documented failure cases).
7. **Schema + validation:** Pydantic models, cross-field rules, tariff config stub. DoD: tests for each rule (valid bill, slab mismatch, outlier month).
8. **Confidence:** field and overall confidence + status thresholds. DoD: calibration table (bucket vs error rate).

### Week 3 — Streamlit UX and gating
9. **Bill scanner page:** upload → preview → OCR → editable form. DoD: works end-to-end on 5 bills.
10. **Confirmation gate:** `confirmed_bill` in session state; sizing input function refuses unconfirmed data. DoD: test that `sizing_inputs()` raises without confirmation.
11. **Error states:** corrupt file, PDF, low confidence, not-MGVCL, validation issues. DoD: each state has a screenshot/test.
12. **Caching:** `st.cache_data(scope="session")` keyed by bytes. DoD: second rerun is instant; no re-OCR on widget change.

### Week 4 — Recommendation, privacy, wrap-up
13. **Recommendation engine:** panel profiles, scoring matrix, explanation. DoD: 5 sample sites produce plausible rankings and explanations.
14. **Sensitivity check:** weights ±20%, 20 records. DoD: short note on ranking stability.
15. **Privacy hardening:** telemetry off, no disk writes, redacted logs, `.gitignore`. DoD: privacy checklist all checked.
16. **End-to-end:** bill → confirmation → sizing → recommendation → PDF report. DoD: one demo scenario with a real (anonymized) bill.
17. **Docs:** README (install Tesseract, run app), known limitations, next steps. DoD: a new student can run it from scratch.

### Stretch (only after v1)
- ROI/template crop for each field (higher accuracy on a stable bill layout).
- Second OCR pass with `guj` for month/labels.
- Optional EasyOCR English fallback behind a toggle (if it measurably helps).
- Encrypted history with a "delete all" button.
- Compare rule-based ranking with a simple decision tree trained on synthetic labels (as a consistency check only).

---

## 12. Sources

Official documentation reviewed for this report:

- Tesseract installation (Windows installer, languages): <https://tesseract-ocr.github.io/tessdoc/Installation.html>
- Tesseract output quality (DPI, binarisation, deskew, PSM, whitelist, tables): <https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html>
- Tesseract language data (`guj` confirmed in the official list): <https://tesseract-ocr.github.io/tessdoc/Data-Files.html>
- EasyOCR (languages, install, API): <https://github.com/JaidedAI/EasyOCR>
- PaddleOCR (100+ languages, PP-StructureV3, platforms): <https://github.com/PaddlePaddle/PaddleOCR>
- docTR (PyTorch OCR, layout/tables, install): <https://github.com/mindee/doctr>
- TrOCR (transformers model docs): <https://huggingface.co/docs/transformers/model_doc/trocr>
- Streamlit `st.file_uploader`: <https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader>
- Streamlit caching (`st.cache_data` vs `st.cache_resource`, `scope="session"`): <https://docs.streamlit.io/develop/concepts/architecture/caching>
- Streamlit session state (limitations): <https://docs.streamlit.io/develop/concepts/architecture/session-state>
- Streamlit `st.status`: <https://docs.streamlit.io/develop/api-reference/status/st.status>

MGVCL/GERC tariff figures: not sourced from third-party calculators because they conflict. The app must use the current GERC tariff order or the values printed on an actual MGVCL bill, stored in a versioned `TariffConfig`.
