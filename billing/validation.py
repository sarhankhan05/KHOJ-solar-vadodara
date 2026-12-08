"""Cross-field validation of a parsed MGVCL bill.

Rules
-----
- Units and sanctioned load are required and must be in plausible ranges.
- The fixed charge must match the sanctioned-load band (GERC tariff).
- If the printed components are present, the total must exceed their sum.
- The average all-in rate (total / units) must be plausible for MGVCL.

The bill is never silently trusted: the UI requires explicit user
confirmation before any value reaches the sizing engine.
"""

from __future__ import annotations

from core.tariff import DEFAULT_TARIFF, fixed_charge_inr

from .schemas import REQUIRED_FIELDS, FieldEvidence, MGVCLBill, ValidationIssue

#: Plausible ranges for parsed numeric fields.
FIELD_RANGES: dict[str, tuple[float, float]] = {
    "units_consumed_kwh": (0.0, 5_000.0),
    "sanctioned_load_kw": (0.5, 25.0),
    "fixed_charges_inr": (0.0, 5_000.0),
    "fpppa_inr": (-10_000.0, 50_000.0),
    "electricity_duty_inr": (0.0, 50_000.0),
    "total_bill_inr": (0.0, 500_000.0),
}


def in_range(field: str, value: float) -> bool:
    """True when the value lies in the documented range (or no range is set)."""
    bounds = FIELD_RANGES.get(field)
    if bounds is None:
        return True
    low, high = bounds
    return low <= value <= high


def validate_bill(bill: MGVCLBill) -> tuple[ValidationIssue, ...]:
    """Run all cross-field checks and return the issues found."""
    issues: list[ValidationIssue] = []

    if bill.units_consumed_kwh is None:
        issues.append(
            ValidationIssue(
                "units_consumed_kwh", "error", "Units consumed were not found."
            )
        )
    elif not in_range("units_consumed_kwh", bill.units_consumed_kwh):
        issues.append(
            ValidationIssue(
                "units_consumed_kwh",
                "error",
                f"Units {bill.units_consumed_kwh:,.0f} kWh are outside the plausible "
                "0-5,000 range - check for a misread digit.",
            )
        )

    if bill.sanctioned_load_kw is None:
        issues.append(
            ValidationIssue(
                "sanctioned_load_kw", "error", "Sanctioned load was not found."
            )
        )
    elif not in_range("sanctioned_load_kw", bill.sanctioned_load_kw):
        issues.append(
            ValidationIssue(
                "sanctioned_load_kw",
                "error",
                f"Sanctioned load {bill.sanctioned_load_kw:g} kW is outside the "
                "plausible 0.5-25 kW range.",
            )
        )

    if bill.billing_period_months is not None and not 1 <= bill.billing_period_months <= 12:
        issues.append(
            ValidationIssue(
                "billing_period_months",
                "warning",
                f"Billing period {bill.billing_period_months} months is implausible.",
            )
        )

    if bill.solar_generation_kwh and (
        bill.units_consumed_kwh is None or bill.units_consumed_kwh == 0
    ):
        issues.append(
            ValidationIssue(
                "units_consumed_kwh",
                "warning",
                "This is a solar customer: the bill shows net units of 0 after "
                "generation. Enter total household consumption manually if you "
                "want to size a new system from it.",
            )
        )

    if bill.fixed_charges_inr is not None and bill.sanctioned_load_kw is not None:
        months = bill.billing_period_months or 1
        expected = fixed_charge_inr(bill.sanctioned_load_kw, DEFAULT_TARIFF) * months
        if abs(bill.fixed_charges_inr - expected) > max(10.0, 0.25 * expected):
            issues.append(
                ValidationIssue(
                    "fixed_charges_inr",
                    "warning",
                    f"Fixed charge Rs {bill.fixed_charges_inr:,.2f} does not match the "
                    f"Rs {expected:,.0f} band for {bill.sanctioned_load_kw:g} kW over "
                    f"{months} month(s).",
                )
            )

    components = (
        bill.fixed_charges_inr,
        bill.fpppa_inr,
        bill.electricity_duty_inr,
    )
    if bill.total_bill_inr is not None and all(c is not None for c in components):
        implied_energy = bill.total_bill_inr - sum(c for c in components if c is not None)
        if implied_energy <= 0:
            issues.append(
                ValidationIssue(
                    "total_bill_inr",
                    "warning",
                    "Total is not larger than the printed fixed + FPPPA + duty "
                    "components - at least one number is probably misread.",
                )
            )

    if (
        bill.units_consumed_kwh
        and bill.total_bill_inr is not None
        and bill.units_consumed_kwh > 0
    ):
        average_rate = bill.total_bill_inr / bill.units_consumed_kwh
        fixed = bill.fixed_charges_inr or 0.0
        # Bills close to the fixed charge alone are normal for solar customers.
        if bill.total_bill_inr > fixed * 1.5 + 50 and not 2.0 <= average_rate <= 20.0:
            issues.append(
                ValidationIssue(
                    "total_bill_inr",
                    "warning",
                    f"Average rate Rs {average_rate:,.2f}/kWh is implausible for a "
                    "residential MGVCL bill (expected Rs 2-20/kWh).",
                )
            )

    return tuple(issues)


def overall_confidence(evidence: dict[str, FieldEvidence]) -> float:
    """Minimum confidence over the required fields (0 if any is missing)."""
    scores = [
        evidence[field].confidence for field in REQUIRED_FIELDS if field in evidence
    ]
    if len(scores) < len(REQUIRED_FIELDS):
        return 0.0
    return min(scores)


__all__ = ["FIELD_RANGES", "in_range", "overall_confidence", "validate_bill"]
