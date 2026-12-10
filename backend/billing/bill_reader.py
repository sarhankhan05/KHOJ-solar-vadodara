"""Read an MGVCL bill from a PDF, a photo or pasted text - with voting.

One OCR pass on a phone photo is a coin flip. This module:

1. runs several OCR reads (different shadow-flattening / binarisation /
   segmentation settings), lazily, and stops as soon as two reads agree;
2. parses every read and scores it by what the parser could actually use
   (required fields in range, month, total ...), not by Tesseract's own
   confidence;
3. votes per field between the reads and fills gaps from the other reads;
4. takes a "second look" at the H.P/K.W row at higher zoom when the sanctioned
   load is still missing;
5. warns the user when the reads disagree, so a wrong digit is never silent.

Nothing is stored or sent anywhere; the user still confirms every value.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .bill_parser import clean_ocr_text, parse_mgvcl_bill_text
from .schemas import FieldEvidence, MGVCLBill, ParsedBill, REQUIRED_FIELDS, ValidationIssue
from .validation import in_range, overall_confidence, validate_bill

PHOTO_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}

#: Fields that are voted on between reads.
_VOTED = (
    "units_consumed_kwh",
    "sanctioned_load_kw",
    "total_bill_inr",
    "billing_month",
    "consumer_number",
    "fixed_charges_inr",
)


@dataclass
class ReadResult:
    """Outcome of reading one bill."""

    parsed: ParsedBill
    text: str
    ocr_confidence: float | None
    source: str  # "pdf" | "pdf-scan" | "photo" | "text"
    reads: int = 0
    notes: list[str] = field(default_factory=list)


def _score(parsed: ParsedBill) -> float:
    """How useful a read is: what the parser could use, not Tesseract's mood."""
    bill = parsed.bill
    score = 0.0
    for name in REQUIRED_FIELDS:
        value = getattr(bill, name)
        if value is not None and in_range(name, float(value)):
            score += 4.0
    for name, weight in (
        ("billing_month", 1.0),
        ("total_bill_inr", 1.0),
        ("consumer_number", 0.5),
        ("billing_period_months", 0.3),
        ("fixed_charges_inr", 0.3),
    ):
        if getattr(bill, name) is not None:
            score += weight
    score -= 1.5 * sum(1 for issue in parsed.issues if issue.severity == "error")
    score -= 0.3 * sum(1 for issue in parsed.issues if issue.severity == "warning")
    return score + parsed.overall_confidence


def _complete(parsed: ParsedBill) -> bool:
    bill = parsed.bill
    return all(
        getattr(bill, name) is not None and in_range(name, float(getattr(bill, name)))
        for name in REQUIRED_FIELDS
    ) and bill.billing_month is not None


def _agree(a: ParsedBill, b: ParsedBill) -> bool:
    """Two reads agree on every required field (and neither is missing one)."""
    for name in REQUIRED_FIELDS:
        va, vb = getattr(a.bill, name), getattr(b.bill, name)
        if va is None or vb is None or abs(va - vb) > 1e-6:
            return False
    return True


def _merge(parses: list[ParsedBill], notes: list[str]) -> ParsedBill:
    """Vote per field between reads; fill gaps from the other reads."""
    ranked = sorted(parses, key=_score, reverse=True)
    base = ranked[0]
    updates: dict[str, object] = {}
    evidence: dict[str, FieldEvidence] = dict(base.evidence)
    issues_extra: list[ValidationIssue] = []

    for name in _VOTED:
        candidates = [
            (getattr(p.bill, name), p)
            for p in ranked
            if getattr(p.bill, name) is not None
            and (not isinstance(getattr(p.bill, name), float) or in_range(name, getattr(p.bill, name)))
        ]
        if not candidates:
            continue
        votes = Counter(value for value, _ in candidates)
        top_value, top_count = max(votes.items(), key=lambda item: item[1])
        base_value = getattr(base.bill, name)
        base_in_range = base_value is not None and (
            not isinstance(base_value, float) or in_range(name, base_value)
        )
        # Majority wins when it is a real majority; otherwise keep the best read's value.
        chosen = top_value if top_count >= 2 and top_count > votes.get(base_value, 0) else (
            base_value if base_in_range else top_value
        )
        if chosen != base_value:
            updates[name] = chosen
            donor = next(p for value, p in candidates if value == chosen)
            if name in donor.evidence:
                evidence[name] = donor.evidence[name]
        distinct = {value for value, _ in candidates}
        if len(distinct) > 1 and name in REQUIRED_FIELDS:
            label = "Units" if name == "units_consumed_kwh" else "Sanctioned load"
            others = ", ".join(f"{v:g}" for v in sorted(distinct) if v != chosen)
            issues_extra.append(
                ValidationIssue(
                    name,
                    "warning",
                    f"{label}: the photo read two ways ({chosen:g} and {others}). "
                    f"Using {chosen:g} - please check it against your bill.",
                )
            )
            notes.append(f"{name} disagreed between reads")

    # Fill every other field the base read missed.
    for p in ranked[1:]:
        for name, value in p.bill.model_dump().items():
            if name in _VOTED:
                continue
            if value is not None and getattr(base.bill, name) is None and name not in updates:
                updates[name] = value
                if name in p.evidence:
                    evidence[name] = p.evidence[name]

    bill = base.bill.model_copy(update=updates) if updates else base.bill
    # Evidence for a voted value agreed by several reads is more trustworthy.
    for name in REQUIRED_FIELDS:
        if name in evidence:
            agreeing = sum(1 for p in parses if getattr(p.bill, name) == getattr(bill, name))
            if agreeing >= 2:
                ev = evidence[name]
                evidence[name] = FieldEvidence(
                    field=ev.field,
                    raw_value=ev.raw_value,
                    confidence=min(1.0, ev.confidence + 0.08 * (agreeing - 1)),
                    match_score=ev.match_score,
                )
    issues = tuple(validate_bill(bill)) + tuple(issues_extra)
    return ParsedBill(
        bill=bill,
        evidence=evidence,
        issues=issues,
        overall_confidence=overall_confidence(evidence),
        raw_text=base.raw_text,
    )


def _with_load_from_row(parsed: ParsedBill, row: str, ocr_conf: float | None) -> ParsedBill:
    """Re-parse with the zoomed row appended, so the row fallback can use it."""
    return parse_mgvcl_bill_text(parsed.raw_text + "\nH.P/K.W\n" + row, ocr_conf)


def read_photo(data: bytes, lang: str = "eng", max_reads: int = 8) -> ReadResult:
    """OCR a bill photo with the multi-read pipeline."""
    from .bill_ocr import iter_ocr_reads, second_look

    parses: list[ParsedBill] = []
    reads: list = []
    notes: list[str] = []
    best_read = None
    for read in iter_ocr_reads(data, lang):
        reads.append(read)
        if not read.text.strip():
            continue
        try:
            parsed = parse_mgvcl_bill_text(read.text, read.confidence)
        except ValueError:
            continue
        parses.append(parsed)
        if len(parses) >= 2 and _agree(parses[-2], parses[-1]) and _complete(parses[-1]):
            break
        if len(reads) >= max_reads:
            break
    if not parses:
        raise ValueError(
            "I could not find any text in this photo. Try again in good light, "
            "with the whole bill flat and in focus."
        )

    merged = _merge(parses, notes)

    if merged.bill.sanctioned_load_kw is None or merged.evidence.get("sanctioned_load_kw") is None:
        # Targeted second look at the H.P/K.W row on the most confident reads.
        for read in sorted(reads, key=lambda r: r.confidence, reverse=True)[:2]:
            try:
                row = second_look(
                    read,
                    r"^h\.?p\/?k\.?w\.?$|^hp/kw$|k\.?w\.?$|હો\.?પા|કિ\.?વો",
                    lang,
                )
            except Exception:  # noqa: BLE001 - optional refinement
                row = None
            if not row:
                continue
            retry = _with_load_from_row(merged, row, read.confidence)
            if retry.bill.sanctioned_load_kw is not None:
                parses.append(retry)
                merged = _merge(parses, notes)
                notes.append("sanctioned load recovered with a closer look at its row")
                break

    best = max(reads, key=lambda r: r.confidence)
    mean_conf = sum(r.confidence for r in reads) / len(reads)
    return ReadResult(
        parsed=merged,
        text=merged.raw_text,
        ocr_confidence=max(best.confidence, mean_conf),
        source="photo",
        reads=len(reads),
        notes=notes,
    )


def read_pdf(data: bytes, lang: str = "eng") -> ReadResult:
    """PDF: use the text layer; fall back to OCR of the rendered pages for scans."""
    from .bill_ocr import extract_pdf_text, pdf_page_images

    try:
        text = extract_pdf_text(data)
        return ReadResult(parse_mgvcl_bill_text(text, None), text, None, "pdf", 0, [])
    except ValueError:
        pass  # no text layer: it is a scan
    last_error: Exception | None = None
    for png in pdf_page_images(data):
        try:
            result = read_photo(png, lang)
        except ValueError as exc:
            last_error = exc
            continue
        if result.parsed.bill.units_consumed_kwh is not None:
            result.source = "pdf-scan"
            return result
    raise ValueError(
        str(last_error) if last_error else "Could not read any text from this PDF scan."
    )


def read_bill(data: bytes, filename: str, lang: str = "eng") -> ReadResult:
    """Read a bill file (PDF or photo)."""
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return read_pdf(data, lang)
    if suffix in PHOTO_SUFFIXES:
        return read_photo(data, lang)
    raise ValueError(f"unsupported bill file type: {suffix or 'unknown'}")


def read_text(text: str) -> ReadResult:
    """Pasted bill text."""
    cleaned = clean_ocr_text(text)
    return ReadResult(parse_mgvcl_bill_text(cleaned, None), cleaned, None, "text", 0, [])


__all__ = ["ReadResult", "read_bill", "read_pdf", "read_photo", "read_text"]
