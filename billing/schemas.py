"""Schema and evidence types for an MGVCL electricity bill.

The model is intentionally permissive: it stores whatever the parser found,
and range/sum checks live in ``billing.validation`` so a bad OCR read becomes
a visible issue instead of an exception.

Field list follows the research report
``research/ai-researcher/OCR_AND_RECOMMENDATION_RESEARCH.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel

#: Fields the sizing engine cannot work without.
REQUIRED_FIELDS: tuple[str, ...] = ("units_consumed_kwh", "sanctioned_load_kw")


class MGVCLBill(BaseModel):
    """Structured contents of one MGVCL bill."""

    consumer_number: str | None = None
    billing_month: str | None = None  # normalised YYYY-MM
    bill_date: date | None = None
    due_date: date | None = None
    units_consumed_kwh: float | None = None
    sanctioned_load_kw: float | None = None
    billing_period_months: int | None = None
    solar_generation_kwh: float | None = None
    tariff_category: str | None = None
    fixed_charges_inr: float | None = None
    fpppa_inr: float | None = None
    electricity_duty_inr: float | None = None
    total_bill_inr: float | None = None
    meter_number: str | None = None


@dataclass(frozen=True)
class FieldEvidence:
    """Why we believe one parsed field."""

    field: str
    raw_value: str
    confidence: float
    match_score: float


@dataclass(frozen=True)
class ValidationIssue:
    """A problem found while cross-checking the parsed bill."""

    field: str
    severity: str  # "error" | "warning"
    message: str


@dataclass(frozen=True)
class ParsedBill:
    """Parser output: the bill, the evidence and the validation issues."""

    bill: MGVCLBill
    evidence: dict[str, FieldEvidence]
    issues: tuple[ValidationIssue, ...]
    overall_confidence: float
    raw_text: str


def field_confidence(
    ocr_confidence: float | None, match_score: float, validation_score: float
) -> float:
    """Per-field confidence: ``0.5 OCR + 0.3 match + 0.2 validation``.

    With no OCR (pasted text or a digital PDF) the OCR term is 1.0.
    """
    ocr = 1.0 if ocr_confidence is None else ocr_confidence
    return max(0.0, min(1.0, 0.5 * ocr + 0.3 * match_score + 0.2 * validation_score))


def confidence_band(score: float) -> str:
    """Traffic-light band used by the UI."""
    if score >= 0.80:
        return "green"
    if score >= 0.55:
        return "amber"
    return "red"


__all__ = [
    "FieldEvidence",
    "MGVCLBill",
    "ParsedBill",
    "REQUIRED_FIELDS",
    "ValidationIssue",
    "confidence_band",
    "field_confidence",
]
