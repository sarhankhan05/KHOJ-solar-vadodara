"""25-year generation forecast with module degradation.

Formulas (see ``docs/FORMULAS.md``)
-----------------------------------
F4  First-year energy:  ``E1 = S x PSH x 365 x PR x (1 - d1)``
F5  Year-y energy:      ``Ey = E1 x (1 - d)^(y-1)``, ``y = 2..25``
F6  Lifetime energy:    ``sum(Ey) = E1 x (1 - (1-d)^n) / d`` for ``d > 0``
F7  Retention:          ``R_y = (1 - d1) x (1 - d)^(y-1)``

References
----------
- Project brief, "25-Year Generation Forecast (Year-by-Year Degradation)"
  slide: first-year Light-Induced Degradation ``d1 = 1.5-2.0 %`` and annual
  ``d = 0.45-0.55 %`` for Mono PERC / N-type.
- Rahman, T. et al. *Investigation of Degradation of Solar Photovoltaics: A
  Review of Aging Factors, Impacts, and Future Directions toward Sustainable
  Energy Management.* Energies 2023, 16, 3706.
  https://doi.org/10.3390/en16093706
  Section 1: 0.6-0.7 %/yr typical. Section 3: NREL 0.7-1 %/yr for aged
  mono/poly. Table 2: -0.8 to -4.9 %/yr across field studies, -1.4 %/yr for
  28-year-old mono-Si modules in India. Sections 3.1-3.5 and Table 7:
  dust, discoloration, cracks/hotspots, delamination, temperature and
  humidity are the dominant aging factors.
- Technology presets follow manufacturer performance warranties (PERC ~85 %
  at year 25, TOPCon ~87 %, HJT ~92 %, polycrystalline ~80 %).

Why the presets are higher than the warranty
--------------------------------------------
Vadodara is hot (May max ~41 C) with a humid monsoon. The research shows
field degradation in hot climates is well above datasheet values, so the
"base" annual rate is a hot-climate adjustment of the warranty rate and the
"conservative" scenario represents the paper's higher field observations.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Lower bound of the annual degradation scenario band (best case).
OPTIMISTIC_ANNUAL_DEGRADATION = 0.0045
#: Upper bound of the annual degradation scenario band (hot/humid, aging).
CONSERVATIVE_ANNUAL_DEGRADATION = 0.0090

#: Multipliers applied to a technology preset's base rate for the fan chart.
SCENARIO_MULTIPLIERS: dict[str, float] = {
    "optimistic": 0.75,
    "base": 1.0,
    "conservative": 1.5,
}


@dataclass(frozen=True)
class TechnologyPreset:
    """Degradation parameters for one module technology."""

    key: str
    label: str
    first_year_loss: float
    annual_degradation: float
    warranty_retention_at_25: float
    note: str


#: Technology presets. ``annual_degradation`` is the Vadodara base case.
TECHNOLOGY_PRESETS: dict[str, TechnologyPreset] = {
    "mono_perc": TechnologyPreset(
        key="mono_perc",
        label="Mono PERC",
        first_year_loss=0.020,
        annual_degradation=0.0065,
        warranty_retention_at_25=0.85,
        note="p-type; highest LID; 25-yr performance warranty ~84-85 %",
    ),
    "topcon": TechnologyPreset(
        key="topcon",
        label="TOPCon (N-type)",
        first_year_loss=0.010,
        annual_degradation=0.0060,
        warranty_retention_at_25=0.87,
        note="n-type; low LID; 30-yr warranty ~87 % at year 25",
    ),
    "hjt": TechnologyPreset(
        key="hjt",
        label="HJT (N-type)",
        first_year_loss=0.008,
        annual_degradation=0.0055,
        warranty_retention_at_25=0.92,
        note="n-type; lowest degradation; premium price",
    ),
    "poly": TechnologyPreset(
        key="poly",
        label="Polycrystalline",
        first_year_loss=0.020,
        annual_degradation=0.0075,
        warranty_retention_at_25=0.80,
        note="legacy p-type; highest degradation",
    ),
    "unknown": TechnologyPreset(
        key="unknown",
        label="Unknown / mixed",
        first_year_loss=0.015,
        annual_degradation=0.0065,
        warranty_retention_at_25=0.85,
        note="fallback when the nameplate data is missing",
    ),
}


def get_preset(key: str) -> TechnologyPreset:
    """Look up a technology preset by key."""
    try:
        return TECHNOLOGY_PRESETS[key]
    except KeyError as exc:
        options = ", ".join(sorted(TECHNOLOGY_PRESETS))
        raise KeyError(f"unknown technology {key!r}; choose one of: {options}") from exc


def first_year_energy_kwh(
    kwp: float, psh: float, pr: float, first_year_loss: float
) -> float:
    """F4: first-year AC energy after light-induced degradation."""
    if kwp <= 0:
        raise ValueError("kwp must be > 0")
    if psh <= 0:
        raise ValueError("psh must be > 0")
    if not 0 < pr <= 1:
        raise ValueError("pr must be in (0, 1]")
    if not 0 <= first_year_loss < 1:
        raise ValueError("first_year_loss must be in [0, 1)")
    return kwp * psh * 365.0 * pr * (1.0 - first_year_loss)


def year_energy_kwh(first_year_energy: float, annual_degradation: float, year: int) -> float:
    """F5: energy produced in ``year`` (1-based).

    Year 1 is the first-year energy itself; each later year is multiplied by
    ``(1 - d)`` once more.
    """
    if year < 1:
        raise ValueError("year must be >= 1")
    if not 0 <= annual_degradation < 1:
        raise ValueError("annual_degradation must be in [0, 1)")
    return first_year_energy * (1.0 - annual_degradation) ** (year - 1)


def lifetime_energy_kwh(
    first_year_energy: float, annual_degradation: float, years: int = 25
) -> float:
    """F6: total energy over ``years`` using the geometric-series closed form.

    ``E1 x (1 - (1-d)^n) / d`` for ``d > 0``, ``E1 x n`` for ``d = 0``.
    """
    if years < 1:
        raise ValueError("years must be >= 1")
    if not 0 <= annual_degradation < 1:
        raise ValueError("annual_degradation must be in [0, 1)")
    if annual_degradation == 0:
        return first_year_energy * years
    return first_year_energy * (1.0 - (1.0 - annual_degradation) ** years) / annual_degradation


def nameplate_retention(
    first_year_loss: float, annual_degradation: float, year: int
) -> float:
    """F7: fraction of nameplate output remaining in ``year``."""
    if year < 1:
        raise ValueError("year must be >= 1")
    return (1.0 - first_year_loss) * (1.0 - annual_degradation) ** (year - 1)


@dataclass(frozen=True)
class YearYield:
    """One row of the degradation curve."""

    year: int
    energy_kwh: float
    retention_vs_first_year: float


@dataclass(frozen=True)
class LifetimeForecast:
    """Complete 25-year forecast for one technology and scenario."""

    preset_key: str
    annual_degradation: float
    first_year_energy_kwh: float
    lifetime_energy_kwh: float
    year25_retention_vs_nameplate: float
    curve: tuple[YearYield, ...]


def degradation_curve(
    first_year_energy: float, annual_degradation: float, years: int = 25
) -> tuple[YearYield, ...]:
    """Year-by-year energy and retention relative to the first year."""
    if years < 1:
        raise ValueError("years must be >= 1")
    rows: list[YearYield] = []
    for year in range(1, years + 1):
        energy = year_energy_kwh(first_year_energy, annual_degradation, year)
        rows.append(
            YearYield(
                year=year,
                energy_kwh=energy,
                retention_vs_first_year=energy / first_year_energy,
            )
        )
    return tuple(rows)


def scenario_rates(preset: TechnologyPreset) -> dict[str, float]:
    """Optimistic / base / conservative annual rates for a technology.

    Preset rate times the scenario multiplier, clamped to the documented
    band [0.45 %, 0.90 %] so every technology shares the same honest bounds
    while keeping its relative ordering in the base case.
    """
    rates: dict[str, float] = {}
    for name, multiplier in SCENARIO_MULTIPLIERS.items():
        rate = preset.annual_degradation * multiplier
        rates[name] = min(
            max(rate, OPTIMISTIC_ANNUAL_DEGRADATION),
            CONSERVATIVE_ANNUAL_DEGRADATION,
        )
    return rates


def forecast_lifetime(
    kwp: float,
    psh: float,
    pr: float,
    preset: TechnologyPreset,
    annual_degradation: float | None = None,
    years: int = 25,
) -> LifetimeForecast:
    """Full F4-F7 forecast for a technology; ``annual_degradation`` overrides the preset."""
    rate = preset.annual_degradation if annual_degradation is None else annual_degradation
    e1 = first_year_energy_kwh(kwp, psh, pr, preset.first_year_loss)
    return LifetimeForecast(
        preset_key=preset.key,
        annual_degradation=rate,
        first_year_energy_kwh=e1,
        lifetime_energy_kwh=lifetime_energy_kwh(e1, rate, years),
        year25_retention_vs_nameplate=nameplate_retention(
            preset.first_year_loss, rate, years
        ),
        curve=degradation_curve(e1, rate, years),
    )


def scenario_forecasts(
    kwp: float, psh: float, pr: float, preset: TechnologyPreset, years: int = 25
) -> dict[str, LifetimeForecast]:
    """Fan chart: optimistic / base / conservative forecasts for one technology."""
    return {
        name: forecast_lifetime(kwp, psh, pr, preset, rate, years)
        for name, rate in scenario_rates(preset).items()
    }


__all__ = [
    "CONSERVATIVE_ANNUAL_DEGRADATION",
    "LifetimeForecast",
    "OPTIMISTIC_ANNUAL_DEGRADATION",
    "SCENARIO_MULTIPLIERS",
    "TECHNOLOGY_PRESETS",
    "TechnologyPreset",
    "YearYield",
    "degradation_curve",
    "first_year_energy_kwh",
    "forecast_lifetime",
    "get_preset",
    "lifetime_energy_kwh",
    "nameplate_retention",
    "scenario_forecasts",
    "scenario_rates",
    "year_energy_kwh",
]
