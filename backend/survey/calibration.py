"""Calibrate the performance ratio (PR) from the Phase 1 survey.

Method (``research/project-researcher/RESEARCH.md`` section 4.3):

**Primary, energy-based (preferred)**::

    PR_energy = (lifetime_kwh / age_years) / (P_dc x 365 x PSH)

averages soiling, shading, temperature, inverter losses and downtime over
the system's life.

**Cross-check, snapshot-based**::

    PR_snap = P_ac / (P_dc x POA/1000)
    PR_snap_temp = PR_snap / (1 + gamma x (T_cell - 25))

with ``gamma`` the datasheet temperature coefficient (fraction/degC). Only
snapshots with POA >= 400 W/m2 are used; one reading is noisy and includes
the soiling of that moment.

Aggregation: median (robust at n~20), IQR, and a bootstrap 95 % CI of the
median. The default is clamped to [0.65, 0.85] and rounded to two decimals.
Degradation is NOT estimated from the age-vs-PR cross-section (age is
confounded with technology, soiling and installation year) - it stays a
literature-based preset.
"""

from __future__ import annotations

import json
import random
import statistics
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .loader import SiteRecord, SurveyData

#: Annual horizontal PSH used for the energy-based PR (NASA POWER).
DEFAULT_PSH = 5.41
#: PRs outside this range are treated as unusable (meter reset, bad Wp, ...).
PR_USABLE_RANGE = (0.50, 1.05)
#: The calibrated default is clamped to the documented admissible range.
PR_CLAMP = (0.65, 0.85)
#: A new system has no aging/soiling yet; the survey median includes ~5-year-old
#: systems, so this bonus converts it to a new-system estimate (research: +0.02-0.04).
NEW_SYSTEM_PR_BONUS = 0.03
#: Cap for the new-system default (research recommendation).
PR_DEFAULT_MAX = 0.82
#: Minimum POA irradiance for a meaningful snapshot.
MIN_POA_WM2 = 400.0
#: Snapshot vs energy PR disagreement that triggers review.
MAX_PR_GAP = 0.10

CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "calibration.json"


@dataclass(frozen=True)
class SiteMetrics:
    """Per-site PR evidence."""

    site_id: str
    dc_kwp: float | None
    age_years: float | None
    annual_energy_kwh: float | None
    specific_yield_kwh_per_kwp: float | None
    pr_energy: float | None
    pr_snapshot: float | None
    pr_snapshot_temp_corrected: float | None
    usable: bool
    flags: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "site_id": self.site_id,
            "dc_kwp": _round(self.dc_kwp),
            "age_years": _round(self.age_years),
            "annual_energy_kwh": _round(self.annual_energy_kwh),
            "specific_yield_kwh_per_kwp": _round(self.specific_yield_kwh_per_kwp),
            "pr_energy": _round(self.pr_energy, 4),
            "pr_snapshot": _round(self.pr_snapshot, 4),
            "pr_snapshot_temp_corrected": _round(
                self.pr_snapshot_temp_corrected, 4
            ),
            "usable": self.usable,
            "flags": list(self.flags),
        }


@dataclass(frozen=True)
class CalibrationResult:
    """Aggregated calibration, written to ``config/calibration.json``."""

    generated_at: str
    source_name: str
    psh_annual: float
    n_sites: int
    n_used: int
    n_flagged: int
    pr_median: float
    pr_iqr: tuple[float, float]
    pr_ci95: tuple[float, float]
    pr_default: float
    sites: tuple[SiteMetrics, ...]

    def to_dict(self) -> dict:
        return {
            "generated_at": self.generated_at,
            "source_file": self.source_name,
            "psh_annual": self.psh_annual,
            "n_sites": self.n_sites,
            "n_used": self.n_used,
            "n_flagged": self.n_flagged,
            "pr_median": round(self.pr_median, 4),
            "pr_iqr": [round(v, 4) for v in self.pr_iqr],
            "pr_ci95": [round(v, 4) for v in self.pr_ci95],
            "pr_default": self.pr_default,
            "sites": [site.to_dict() for site in self.sites],
        }


def _round(value: float | None, digits: int = 3) -> float | None:
    return None if value is None else round(value, digits)


def site_metrics(record: SiteRecord, psh: float = DEFAULT_PSH) -> SiteMetrics:
    """Compute the energy-based and snapshot PR for one site."""
    flags: list[str] = []
    dc_kwp = record.dc_kwp
    age = record.system_age_years
    lifetime = record.lifetime_kwh

    if dc_kwp is None:
        flags.append("missing_capacity")
    if not age:
        flags.append("missing_age")
    if lifetime is None:
        flags.append("missing_lifetime")

    annual_energy = specific_yield = pr_energy = None
    if dc_kwp and age and lifetime is not None:
        annual_energy = lifetime / age
        specific_yield = annual_energy / dc_kwp
        pr_energy = specific_yield / (365.0 * psh)
        if not PR_USABLE_RANGE[0] <= pr_energy <= PR_USABLE_RANGE[1]:
            flags.append("pr_out_of_range")

    pr_snapshot = pr_snapshot_temp = None
    if (
        dc_kwp
        and record.poa_wm2
        and record.inverter_live_ac_kw is not None
        and record.poa_wm2 >= MIN_POA_WM2
    ):
        pr_snapshot = record.inverter_live_ac_kw / (dc_kwp * record.poa_wm2 / 1000.0)
        if (
            record.panel_surface_temp_c is not None
            and record.temp_coeff_pmax_pct_c is not None
        ):
            gamma = record.temp_coeff_pmax_pct_c / 100.0
            denominator = 1.0 + gamma * (record.panel_surface_temp_c - 25.0)
            if denominator > 0:
                pr_snapshot_temp = pr_snapshot / denominator
        if pr_energy is not None and pr_snapshot_temp is not None:
            if abs(pr_energy - pr_snapshot_temp) > MAX_PR_GAP:
                flags.append("snapshot_mismatch")
    elif record.poa_wm2 is not None and record.poa_wm2 < MIN_POA_WM2:
        flags.append("low_poa_snapshot")

    usable = pr_energy is not None and "pr_out_of_range" not in flags
    return SiteMetrics(
        site_id=record.site_id,
        dc_kwp=dc_kwp,
        age_years=age,
        annual_energy_kwh=annual_energy,
        specific_yield_kwh_per_kwp=specific_yield,
        pr_energy=pr_energy,
        pr_snapshot=pr_snapshot,
        pr_snapshot_temp_corrected=pr_snapshot_temp,
        usable=usable,
        flags=tuple(flags),
    )


def _bootstrap_median_ci(
    values: list[float], resamples: int = 10_000, seed: int = 42
) -> tuple[float, float]:
    """Percentile bootstrap 95 % CI of the median (deterministic seed)."""
    rng = random.Random(seed)
    medians = sorted(
        statistics.median(rng.choices(values, k=len(values)))
        for _ in range(resamples)
    )
    return (
        medians[int(0.025 * resamples)],
        medians[min(int(0.975 * resamples), resamples - 1)],
    )


def calibrate(
    survey: SurveyData,
    psh: float = DEFAULT_PSH,
    resamples: int = 10_000,
    seed: int = 42,
    generated_at: str | None = None,
) -> CalibrationResult:
    """Aggregate the survey into a PR default with uncertainty."""
    metrics = tuple(site_metrics(record, psh) for record in survey.records)
    usable = [m.pr_energy for m in metrics if m.usable and m.pr_energy is not None]
    if not usable:
        raise ValueError("no usable sites: check the survey issues first")

    median = statistics.median(usable)
    if len(usable) > 1:
        quartiles = statistics.quantiles(usable, n=4)
        iqr = (quartiles[0], quartiles[2])
    else:
        iqr = (median, median)
    ci_low, ci_high = _bootstrap_median_ci(usable, resamples, seed)
    pr_default = round(
        min(max(median + NEW_SYSTEM_PR_BONUS, PR_CLAMP[0]), PR_DEFAULT_MAX), 2
    )

    return CalibrationResult(
        generated_at=generated_at
        or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        source_name=survey.source_name,
        psh_annual=psh,
        n_sites=survey.n_sites,
        n_used=len(usable),
        n_flagged=sum(1 for m in metrics if m.flags),
        pr_median=median,
        pr_iqr=iqr,
        pr_ci95=(ci_low, ci_high),
        pr_default=pr_default,
        sites=metrics,
    )


def load_calibration(path: Path = CONFIG_PATH) -> dict | None:
    """Read the calibration artifact, or ``None`` if it has not been built."""
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def calibrated_performance_ratio(fallback: float = 0.76) -> float:
    """PR default for the app: calibrated value when available, else 0.76."""
    data = load_calibration()
    if not data:
        return fallback
    return float(data.get("pr_default", fallback))


__all__ = [
    "CONFIG_PATH",
    "CalibrationResult",
    "DEFAULT_PSH",
    "PR_CLAMP",
    "PR_USABLE_RANGE",
    "SiteMetrics",
    "calibrate",
    "calibrated_performance_ratio",
    "load_calibration",
    "site_metrics",
]
