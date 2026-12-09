"""Request models.

Ranges mirror the Streamlit widgets in ``app.py``. ``monthly_kwh`` and
``load_kw`` are only required to be positive: when a scanned bill is confirmed,
Streamlit feeds those values to the engine without the widget limits, and the
engine's own validation stays the final authority.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class CalcInput(BaseModel):
    # --- Your home (sidebar) ---
    monthly_kwh: float = Field(379.25, gt=0, le=100_000)
    load_kw: float = Field(7.0, gt=0, le=1_000)
    roof_m2: float = Field(105.88, ge=1.0, le=2_000.0)
    roof_type: str = "Bare concrete"
    offset_pct: int = Field(85, ge=50, le=100)
    technology: str | None = None  # preset key; None -> first preset

    # --- Advanced settings ---
    psh: float | None = Field(None, ge=3.0, le=8.0)  # None -> annual average
    pr: float | None = Field(None, ge=0.50, le=0.95)  # None -> calibrated
    area_per_kwp: float = Field(7.0, ge=5.0, le=12.0)
    capex_per_kwp: float = Field(60_000, ge=20_000, le=150_000)
    export_rate: float = Field(2.25, ge=0.0, le=10.0)
    escalation_pct: float = Field(3.0, ge=0.0, le=10.0)
    discount_pct: float = Field(7.0, ge=0.0, le=20.0)

    # --- Panel choice / report tabs ---
    shading: str = "None"  # None | Low | Moderate | High

    # --- Load shifting tab ---
    appliances: list[str] = Field(default_factory=lambda: ["washing_machine", "dishwasher"])
    shift_share: float = Field(0.5, ge=0.0, le=1.0)
    smart_meter: bool = False
