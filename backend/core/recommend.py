"""Explainable panel-technology recommendation.

A weighted scoring matrix, not a trained model: with ~20 unlabelled field
records there is no data to train on, and "what was installed" is a choice,
not a label. Weights follow
``research/ai-researcher/OCR_AND_RECOMMENDATION_RESEARCH.md``:

===============  ======
factor           weight
===============  ======
roof-area fit    0.25
budget           0.20
shading          0.15
albedo/mounting  0.10
temperature      0.10
degradation      0.10
target offset    0.10
===============  ======

The output is decision support: the UI shows every option, the winner, the
runner-up and the winner's weakest factor.
"""

from __future__ import annotations

from dataclasses import dataclass

SHADING_LEVELS: tuple[str, ...] = ("none", "low", "moderate", "high")
_SHADING_SEVERITY = {"none": 0.0, "low": 1 / 3, "moderate": 2 / 3, "high": 1.0}

WEIGHTS: dict[str, float] = {
    "roof_fit": 0.25,
    "budget": 0.20,
    "shading": 0.15,
    "albedo_mounting": 0.10,
    "temperature": 0.10,
    "degradation": 0.10,
    "target_offset": 0.10,
}


@dataclass(frozen=True)
class PanelOption:
    """A technology offered to the household."""

    key: str
    label: str
    m2_per_kwp: float
    relative_cost: float  # 1.0 = cheapest, indicative index (not a quote)
    temp_coefficient_pct_c: float
    annual_degradation: float
    warranty_retention_25: float
    bifacial: bool = False


#: Indicator values from the researched technology presets and warranties.
PANEL_OPTIONS: tuple[PanelOption, ...] = (
    PanelOption("poly", "Polycrystalline", 7.4, 1.00, -0.35, 0.0075, 0.80),
    PanelOption("mono_perc", "Mono PERC", 7.0, 1.10, -0.35, 0.0065, 0.85),
    PanelOption("topcon", "TOPCon (N-type)", 6.6, 1.18, -0.29, 0.0060, 0.87),
    PanelOption("hjt", "HJT (N-type)", 6.4, 1.35, -0.26, 0.0055, 0.92),
    PanelOption(
        "bifacial", "Bifacial (TOPCon)", 7.6, 1.20, -0.29, 0.0060, 0.87, True
    ),
)

_OPTION_BY_KEY = {option.key: option for option in PANEL_OPTIONS}


def get_option(key: str) -> PanelOption:
    """Look up a panel option by key."""
    try:
        return _OPTION_BY_KEY[key]
    except KeyError as exc:
        options = ", ".join(sorted(_OPTION_BY_KEY))
        raise KeyError(f"unknown panel option {key!r}; choose one of: {options}") from exc


@dataclass(frozen=True)
class RecommendationInput:
    """Household facts that change the ranking."""

    required_kwp: float
    roof_area_m2: float
    roof_albedo: float
    shading_level: str = "none"
    target_offset: float = 0.85

    def __post_init__(self) -> None:
        if self.required_kwp <= 0:
            raise ValueError("required_kwp must be > 0")
        if self.roof_area_m2 <= 0:
            raise ValueError("roof_area_m2 must be > 0")
        if not 0 <= self.roof_albedo <= 1:
            raise ValueError("roof_albedo must be in [0, 1]")
        if self.shading_level not in SHADING_LEVELS:
            raise ValueError(f"shading_level must be one of {SHADING_LEVELS}")
        if not 0 < self.target_offset <= 1:
            raise ValueError("target_offset must be in (0, 1]")


@dataclass(frozen=True)
class PanelScore:
    """Weighted result for one technology."""

    option: PanelOption
    match_pct: float
    factor_scores: dict[str, float]
    weakest_factor: str


def _normalise(value: float, low: float, high: float) -> float:
    if high == low:
        return 0.5
    return max(0.0, min(1.0, (value - low) / (high - low)))


def _cost_scores() -> dict[str, float]:
    costs = [option.relative_cost for option in PANEL_OPTIONS]
    low, high = min(costs), max(costs)
    return {
        option.key: 1.0 - _normalise(option.relative_cost, low, high)
        for option in PANEL_OPTIONS
    }


def _factor_scores(
    option: PanelOption, inputs: RecommendationInput, cost_scores: dict[str, float]
) -> dict[str, float]:
    severity = _SHADING_SEVERITY[inputs.shading_level]
    albedo_norm = _normalise(inputs.roof_albedo, 0.10, 0.90)
    retention_norm = _normalise(option.warranty_retention_25, 0.80, 0.92)

    return {
        # Can the roof physically host the required kWp with this technology?
        "roof_fit": min(
            1.0, inputs.roof_area_m2 / (inputs.required_kwp * option.m2_per_kwp)
        ),
        "budget": cost_scores[option.key],
        # Bifacial loses its rear-side advantage when shaded; others equal.
        "shading": (1.0 - severity) if option.bifacial else 0.7,
        # Rear-side gain needs high albedo and elevated mounting (capped 0.6).
        "albedo_mounting": (
            0.2 + 0.6 * albedo_norm if option.bifacial else 0.5
        ),
        # Map the datasheet coefficient from -0.42 (worst) to -0.24 (best).
        "temperature": _normalise(option.temp_coefficient_pct_c, -0.42, -0.24),
        # Map annual degradation from 0.75 % (worst) to 0.50 % (best).
        "degradation": 1.0 - _normalise(option.annual_degradation, 0.0050, 0.0075),
        # The higher the target offset, the more year-25 retention matters.
        "target_offset": 0.5 + 0.5 * retention_norm * inputs.target_offset,
    }


def score_panels(inputs: RecommendationInput) -> tuple[PanelScore, ...]:
    """Rank the technologies by weighted match (best first)."""
    cost_scores = _cost_scores()
    scored: list[PanelScore] = []
    for option in PANEL_OPTIONS:
        factors = _factor_scores(option, inputs, cost_scores)
        weighted = sum(WEIGHTS[name] * score for name, score in factors.items())
        scored.append(
            PanelScore(
                option=option,
                match_pct=weighted * 100.0,
                factor_scores=factors,
                weakest_factor=min(factors, key=factors.get),
            )
        )
    return tuple(sorted(scored, key=lambda item: (-item.match_pct, item.option.key)))


__all__ = [
    "PANEL_OPTIONS",
    "PanelOption",
    "PanelScore",
    "RecommendationInput",
    "SHADING_LEVELS",
    "WEIGHTS",
    "get_option",
    "score_panels",
]
