"""Label-anchored parser for MGVCL bill text.

Two real layouts are supported (verified on the Phase 1 bill samples):

**Format A - "Detail of Electricity consumption of meter"** (printed PDF)::

    Month of Bill: Oct,26
    T 1 1.1 S 7.0                      <- H.P/K.W is the last number
    Difference 0 0                     <- KWH difference = billed units
    Solar Meter Import Export Refund/Chargeable
    Difference 116 1687 -1571
    Generation Meter ...
    Difference 572 0 0
    Fixed Chg. 70.00
    15 Total Rs. (13+14) 72.79

**Format B - "E-ELECTRICITY BILL"** (portal PDF)::

    E-ELECTRICITY BILL : OCT-NOV,26
    Tariff Meter Code HP/KW Seasonal Days SD
    RGPU F 3.00 0 2467.00             <- HP/KW
    Total Consumption 354
    Fixed Charges 50.00
    9 Bill Total 52.00

Every field is best-effort and carries a match score; nothing reaches the
sizing engine without explicit user confirmation. Fields that are not found
stay ``None`` and become validation issues.

References: ``research/ai-researcher/OCR_AND_RECOMMENDATION_RESEARCH.md``
(MGVCL schema, validation rules, confidence formula) and the real bill
layouts in the project ``Bills/`` folder (not committed).
"""

from __future__ import annotations

import re
from datetime import date, datetime

from .schemas import (
    FieldEvidence,
    MGVCLBill,
    ParsedBill,
    field_confidence,
)
from .validation import in_range, overall_confidence, validate_bill

_NUMBER = r"[-+]?\d[\d,]*(?:\.\d+)?"

#: field -> ordered ``(regex, match_score)`` attempts (strict first, loose second).
_FIELD_PATTERNS: dict[str, tuple[tuple[str, float], ...]] = {
    "consumer_number": (
        (r"consumer\s*(?:no|number|#)\.?\s*[:\-]?\s*(\d{8,14})", 1.0),
        (r"customer\s*(?:no|number)\.?\s*[:\-]?\s*(\d{8,14})", 1.0),
    ),
    "meter_number": (
        (r"meter\s*n\s*o\.?\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-]{5,19})", 1.0),
        (r"meter\s*(?:no|number)\.?\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-]{5,19})", 1.0),
    ),
    "billing_month": (
        (r"month\s*of\s*bill\s*[:\-]?\s*([A-Za-z]{3,9}[,\s\-]+[A-Za-z]{3,9},?\s*\d{2,4}|[A-Za-z]{3,9},?\s*\d{2,4})", 1.0),
        (
            r"e-?electricity\s*bill\s*[:\-]?\s*"
            r"([A-Za-z]{3,9}(?:[,\s]*-\s*[A-Za-z]{3,9})?,?\s*\d{2,4})",
            0.9,
        ),
        (
            r"(?:બીલ\s*નો\s*માસ|માસ)\s*[:\-]?\s*"
            r"([A-Za-z]{3,9}(?:[,\s]*-\s*[A-Za-z]{3,9})?,?\s*\d{2,4})",
            0.9,
        ),
        (
            r"(?:bill(?:ing)?\s*(?:month|period))\s*[:\-]?\s*"
            r"([A-Za-z]{3,9}[\s\-/]*\d{2,4}|\d{1,2}[/-]\d{4}|\d{4}-\d{2})",
            1.0,
        ),
        (r"\b([A-Za-z]{3},?\s*-\s*[A-Za-z]{3},?\s*\d{2,4})\b", 0.8),
    ),
    "bill_date": (
        (r"bill\s*date\s*[:\-]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})", 1.0),
    ),
    "due_date": (
        (
            r"(?:last\s*date(?:\s*of\s*payment)?|due\s*date)\s*[:\-]?\s*"
            r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
            1.0,
        ),
    ),
    "units_consumed_kwh": (
        (rf"total\s+consumption\s*[:\-]?\s*({_NUMBER})", 1.0),
        (
            rf"(?:total\s+)?units?\s+(?:consumed|billed|used)\s*[:\-]?\s*({_NUMBER})",
            1.0,
        ),
        (rf"(?:ખરેખર\s*કુલ\s*વપરાશ|કુલ\s*વપરાશ|વપરાશ)\s*[:\-]?\s*({_NUMBER})", 0.85),
        (rf"units?\s*[:\-]\s*({_NUMBER})", 0.7),
    ),
    "sanctioned_load_kw": (
        (rf"sanctioned\s*load\s*[:\-]?\s*({_NUMBER})\s*(?:kw|kva)?", 1.0),
        (rf"(?:હો\.?\s*પા\.?\s*/\s*કિ\.?\s*વો\.?|કિ\.?\s*વો\.?)\s*[:\-]?\s*([\d.]+)", 0.85),
        # Format A consumption detail row, e.g. "T 1 1.1 S 7.0" / "S 1 C 3.3 S 1.00".
        (r"^[TS]\s+.*?\bS\s+([\d.]+)\s*$", 0.8),
        # Format B tariff row, e.g. "RGPU F 3.00 0 2467.00" or Gujarati spot "RGPU B 6.5".
        (r"\bRGP[UR]?\s+[A-Z]\s+([\d.]+)", 0.8),
    ),
    "tariff_category": (
        (r"tariff\s*[:\-]?\s*(RGP[UR]?[A-Za-z0-9()\-/ ]{0,20})", 1.0),
        (r"(?:tariff|category)\s*[:\-]?\s*([A-Za-z0-9()\-/ ]{2,40})", 0.7),
    ),
    "fixed_charges_inr": (
        (rf"fixed\s*(?:chg|charges?|amount)\.?\s*[:\-]?\s*({_NUMBER})", 1.0),
    ),
    "fpppa_inr": (
        (rf"fpppa\s*(?:charges?)?\s*[:\-]?\s*({_NUMBER})", 1.0),
        (rf"\bfuel\s*(?:chg|charges?)\.?\s*(?:@\s*[\d.]+\s+)?({_NUMBER})", 0.9),
    ),
    "electricity_duty_inr": (
        (rf"electricity\s*duty\s*[:\-]?\s*({_NUMBER})", 1.0),
        (rf"\bed\s*charges?\s*@\s*[\d.]+\s+({_NUMBER})", 0.9),
    ),
    "total_bill_inr": (
        (rf"total\s*rs\.?\s*\([^)]*\)\s*({_NUMBER})", 1.0),
        (rf"bill\s*total\s*[:\-]?\s*({_NUMBER})", 1.0),
        (rf"net\s*total\s*[:\-]?\s*({_NUMBER})", 0.9),
        (
            rf"(?:total\s*(?:bill)?\s*(?:amount|payable)?|amount\s*payable)"
            rf"\s*[:\-]?\s*({_NUMBER})",
            0.8,
        ),
    ),
}

_DATE_FORMATS: tuple[str, ...] = (
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d/%m/%y",
    "%d-%m-%y",
    "%Y-%m-%d",
)

_FLOAT_FIELDS = {
    "units_consumed_kwh",
    "sanctioned_load_kw",
    "fixed_charges_inr",
    "fpppa_inr",
    "electricity_duty_inr",
    "total_bill_inr",
}



# ---------------------------------------------------------------------------
# OCR clean-up: fix the mistakes Tesseract makes on bill photos before matching.
# ---------------------------------------------------------------------------

#: Words the patterns rely on. A token one typo away from one of these is repaired.
_LABEL_WORDS: tuple[str, ...] = (
    "consumption", "sanctioned", "difference", "electricity", "consumer", "customer",
    "charges", "generation", "payment", "reading", "present", "tariff", "amount",
    "billing", "payable", "reactive", "provisional", "average",
)

#: Real words that sit one letter from a label ("Consumed" vs "Consumer"): never "repair" these.
_REAL_WORDS = frozenset(
    {"consumed", "charged", "generated", "payments", "readings", "presents", "amounts",
     "averages", "tariffs", "billings", "consumes", "customers", "consumers"}
)

_CONFUSABLE_DIGITS = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1", "|": "1"})
_DIGITISH = re.compile(r"[0-9OoIl|]+(?:[.,][0-9OoIl|]+)?")


def _edit_distance_le1(a: str, b: str) -> bool:
    """True when strings differ by at most one insert, delete or substitution."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) <= 1
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    i = j = 0
    skipped = False
    while i < len(short) and j < len(long_):
        if short[i] == long_[j]:
            i += 1
            j += 1
        elif skipped:
            return False
        else:
            skipped = True
            j += 1
    return True


def _repair_token(token: str) -> str:
    stripped = token.rstrip(".,:;")
    tail = token[len(stripped):]
    # Digits read as letters: "1O5" -> "105", "l23" -> "123". Needs a real digit present.
    if (
        _DIGITISH.fullmatch(stripped)
        and re.search(r"\d", stripped)
        and re.search(r"[OoIl|]", stripped)
    ):
        return stripped.translate(_CONFUSABLE_DIGITS) + tail
    # Label words one character off: "Consumptlon" -> "Consumption".
    if stripped.isalpha() and len(stripped) >= 7:
        low = stripped.lower()
        if low not in _LABEL_WORDS and low not in _REAL_WORDS:
            for word in _LABEL_WORDS:
                if abs(len(word) - len(low)) <= 1 and _edit_distance_le1(low, word):
                    return (word.capitalize() if stripped[0].isupper() else word) + tail
    return token


def clean_ocr_text(text: str) -> str:
    """Repair common OCR slips (O/0, l/1, one-letter typos in labels). Idempotent."""
    cleaned_lines = []
    for line in text.splitlines():
        cleaned_lines.append(re.sub(r"\S+", lambda m: _repair_token(m.group(0)), line))
    return "\n".join(cleaned_lines)


def _to_float(raw: str) -> float:
    return float(raw.replace(",", "").strip())


def _parse_date(raw: str) -> date:
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(raw.strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unrecognised date: {raw!r}")


def normalize_billing_month(raw: str) -> str:
    """Normalise a printed billing period to ``YYYY-MM``.

    Accepts ``Oct,26``, ``OCT-NOV,26`` (range: the last month is used),
    ``Jan-2026``, ``January 2026``, ``01/2026`` and ``2026-01``.
    """
    cleaned = re.sub(r"\s+", " ", raw.strip())
    range_match = re.match(
        r"([A-Za-z]{3,9})[,\s]*-\s*([A-Za-z]{3,9}),?\s*(\d{2,4})$", cleaned
    )
    if range_match:
        last_month, year = range_match.group(2), range_match.group(3)
        cleaned = f"{last_month},{year}" if "," in raw else f"{last_month} {year}"

    if re.fullmatch(r"[A-Za-z]{3,9},\d{2}", cleaned):
        return datetime.strptime(cleaned.title(), "%b,%y").strftime("%Y-%m")

    for candidate in (cleaned, cleaned.title()):
        for fmt in ("%b,%Y", "%b-%Y", "%b %Y", "%B %Y", "%m/%Y", "%m-%Y", "%Y-%m"):
            try:
                return datetime.strptime(candidate, fmt).strftime("%Y-%m")
            except ValueError:
                continue
    raise ValueError(f"unrecognised billing month: {raw!r}")


_MONTH_ABBR = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"


def _billing_period_months(text: str) -> int | None:
    """Number of months covered, from reading dates, bill month range, or history."""
    reading = re.search(
        r"from\.?\s*(\d{1,2}[/-][A-Za-z]{3}[/-]\d{2,4})\s*"
        r"to\.?\s*(\d{1,2}[/-][A-Za-z]{3}[/-]\d{2,4})",
        text,
        re.IGNORECASE,
    )
    if reading:
        start = _parse_short_date(reading.group(1))
        end = _parse_short_date(reading.group(2))
        months = (end.year - start.year) * 12 + (end.month - start.month) + 1
        return months if 1 <= months <= 12 else None

    bill_range = re.search(
        rf"\b({_MONTH_ABBR})[,\s]*[-–—/]\s*({_MONTH_ABBR})\b",
        text,
        re.IGNORECASE,
    )
    if bill_range:
        try:
            first = datetime.strptime(bill_range.group(1).title(), "%b").month
            last = datetime.strptime(bill_range.group(2).title(), "%b").month
            return ((last - first) % 12) + 1
        except ValueError:
            pass

    # MGVCL Format B "Last Three Month Units" row lists 3 past billing months
    # (e.g. "Month May Jul Sep"): consecutive 2-month gaps indicate bi-monthly billing.
    history_row = re.search(
        rf"\bMonth\s+({_MONTH_ABBR})\s+({_MONTH_ABBR})\s+({_MONTH_ABBR})\b",
        text,
        re.IGNORECASE,
    )
    if history_row:
        try:
            months = [
                datetime.strptime(history_row.group(k).title(), "%b").month
                for k in (1, 2, 3)
            ]
            step1 = (months[1] - months[0]) % 12
            step2 = (months[2] - months[1]) % 12
            if step1 == step2 and 1 <= step1 <= 3:
                return step1
        except ValueError:
            pass
    return None


def _parse_short_date(raw: str) -> date:
    for fmt in ("%d-%b-%y", "%d-%b-%Y", "%d/%b/%y", "%d/%b/%Y"):
        try:
            return datetime.strptime(raw.strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unrecognised reading date: {raw!r}")


def _load_from_header_row(text: str) -> tuple[str, float] | None:
    """Format A: the row under the ``H.P/K.W`` header, e.g. ``T 1 1.1 S 7.0``.

    Used when the label-anchored patterns missed it (OCR glued the row or lost
    the "S"). Takes the last decimal number on that row and keeps it only when
    it is a plausible load.
    """
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if re.search(r"h\.?\s*p\s*/\s*k\.?\s*w", line, re.IGNORECASE):
            for follower in lines[index + 1 : index + 4]:
                # "T11.1S85": the decimal point was lost but the "S" survived.
                lost_point = re.search(r"[S5]\s*(\d{2,3})\s*$", follower.strip(), re.IGNORECASE)
                if lost_point and "." not in lost_point.group(1):
                    digits = lost_point.group(1)
                    # The bill always prints the load with a decimal point (7.0, 1.00),
                    # so a bare 2-3 digit run lost its point: 85 -> 8.5, 20 -> 2.0,
                    # 120 -> 12.0, 100 / 300 -> 1.00 / 3.00.
                    divisor = 100.0 if digits.endswith("00") else 10.0
                    candidate = float(digits) / divisor
                    if in_range("sanctioned_load_kw", candidate):
                        return f"{candidate:g}", 0.45
                numbers = re.findall(r"\d+\.\d{1,2}|\d+", follower)
                if len(numbers) < 2:
                    continue
                last = numbers[-1]
                if re.fullmatch(r"\d{1,2}\.\d{1,2}", last) and in_range(
                    "sanctioned_load_kw", float(last)
                ):
                    return last, 0.6
    return None


def _match_field(text: str, field: str) -> tuple[str, float] | None:
    for pattern, score in _FIELD_PATTERNS[field]:
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if match:
            return match.group(1).strip(), score
    return None


def _convert(field: str, raw: str) -> object:
    if field in _FLOAT_FIELDS:
        return _to_float(raw)
    if field in ("bill_date", "due_date"):
        return _parse_date(raw)
    if field == "billing_month":
        return normalize_billing_month(raw)
    return raw


def _add_evidence(
    evidence: dict[str, FieldEvidence],
    field: str,
    raw: str,
    match_score: float,
    ocr_confidence: float | None,
    validation_score: float,
) -> None:
    evidence[field] = FieldEvidence(
        field=field,
        raw_value=raw,
        confidence=field_confidence(ocr_confidence, match_score, validation_score),
        match_score=match_score,
    )


def parse_mgvcl_bill_text(
    text: str, ocr_confidence: float | None = None
) -> ParsedBill:
    """Parse one MGVCL bill from text.

    ``ocr_confidence`` is the mean OCR confidence (0-1) when the text came
    from an image; ``None`` for pasted text or a digital PDF text layer.
    """
    if not text or not text.strip():
        raise ValueError("empty bill text")
    text = clean_ocr_text(text)

    values: dict[str, object] = {}
    evidence: dict[str, FieldEvidence] = {}
    for field in _FIELD_PATTERNS:
        match = _match_field(text, field)
        if match is None:
            continue
        raw, match_score = match
        try:
            value = _convert(field, raw)
        except ValueError:
            continue
        values[field] = value
        if field in _FLOAT_FIELDS:
            validation_score = 1.0 if in_range(field, float(value)) else 0.0
        else:
            validation_score = 1.0
        _add_evidence(evidence, field, raw, match_score, ocr_confidence, validation_score)

    # Format B Reading Difference cross-check: on some MGVCL portal e-bills,
    # "Total Consumption" prints a larger cumulative figure while "Reading Difference"
    # is the true billed kWh matching Bill Total and Fuel Charges.
    reading_diff = re.search(
        r"^\s*Reading\s+Difference\s+(-?\d+)\b",
        text,
        re.IGNORECASE | re.MULTILINE,
    )
    if reading_diff:
        diff_units = float(reading_diff.group(1))
        if 0 < diff_units <= 5_000.0:
            cur_units = values.get("units_consumed_kwh")
            total_bill = values.get("total_bill_inr")
            diff_rate_ok = (
                not isinstance(total_bill, float)
                or total_bill <= 0
                or 2.0 <= total_bill / diff_units <= 20.0
            )
            cur_implausible = (
                cur_units is None
                or not in_range("units_consumed_kwh", float(cur_units))
                or (
                    isinstance(total_bill, float)
                    and float(cur_units) > 0
                    and total_bill / float(cur_units) < 2.0
                )
            )
            if cur_implausible and diff_rate_ok:
                values["units_consumed_kwh"] = diff_units
                _add_evidence(
                    evidence,
                    "units_consumed_kwh",
                    reading_diff.group(1),
                    0.9,
                    ocr_confidence,
                    1.0,
                )

    # Format A meter table: the first "Difference" row is the billed KWH.
    difference_rows = re.findall(
        r"^\s*Difference\s+(-?\d+)\s+(-?\d+)(?:\s+(-?\d+))?",
        text,
        re.IGNORECASE | re.MULTILINE,
    )
    if "units_consumed_kwh" not in values and difference_rows:
        raw_units = difference_rows[0][0]
        units = float(raw_units)
        values["units_consumed_kwh"] = units
        _add_evidence(
            evidence,
            "units_consumed_kwh",
            raw_units,
            0.8,
            ocr_confidence,
            1.0 if in_range("units_consumed_kwh", units) else 0.0,
        )

    # Format A generation meter (third difference row) - marks a solar customer.
    if "Generation Meter" in text and len(difference_rows) >= 3:
        raw_generation = difference_rows[2][0]
        generation = float(raw_generation)
        values["solar_generation_kwh"] = generation
        _add_evidence(
            evidence, "solar_generation_kwh", raw_generation, 0.8, ocr_confidence, 1.0
        )

    if "sanctioned_load_kw" not in values:
        row_load = _load_from_header_row(text)
        if row_load is not None:
            raw_load, score = row_load
            load = float(raw_load)
            values["sanctioned_load_kw"] = load
            _add_evidence(
                evidence,
                "sanctioned_load_kw",
                raw_load,
                score,
                ocr_confidence,
                1.0 if in_range("sanctioned_load_kw", load) else 0.0,
            )

    period = _billing_period_months(text)
    if (
        period is None
        and "fixed_charges_inr" in values
        and "sanctioned_load_kw" in values
    ):
        from core.tariff import DEFAULT_TARIFF, fixed_charge_inr

        one_month_fixed = fixed_charge_inr(float(values["sanctioned_load_kw"]), DEFAULT_TARIFF)
        if one_month_fixed > 0 and abs(float(values["fixed_charges_inr"]) - 2.0 * one_month_fixed) <= 1.0:
            period = 2
    if period is not None:
        values["billing_period_months"] = period
        _add_evidence(
            evidence, "billing_period_months", str(period), 0.9, ocr_confidence, 1.0
        )

    bill = MGVCLBill(**values)
    return ParsedBill(
        bill=bill,
        evidence=evidence,
        issues=validate_bill(bill),
        overall_confidence=overall_confidence(evidence),
        raw_text=text,
    )


__all__ = ["clean_ocr_text", "normalize_billing_month", "parse_mgvcl_bill_text"]
