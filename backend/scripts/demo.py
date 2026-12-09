"""Demo: run the sizing and degradation engines on the surveyed 3.3 kWp site.

Field record (Microsoft Forms, Phase 1):
  10 x 330 Wp mono, 7 years old, 105.88 m2 usable roof, 7 kW sanctioned load,
  379.25 kWh/month average, PSH 5.41, PR 0.76.

Run from the project root:

    python scripts/demo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.degradation import get_preset, scenario_forecasts  # noqa: E402
from core.finance import (  # noqa: E402
    FinancialAssumptions,
    generation_schedule,
    run_financial_model,
)
from core.sizing import SizingInput, size_system  # noqa: E402

MONTHLY_KWH = 379.25
ROOF_M2 = 105.88
SANCTIONED_KW = 7.0


def main() -> None:
    inputs = SizingInput(
        annual_consumption_kwh=MONTHLY_KWH * 12,
        target_offset=0.85,
        usable_roof_area_m2=ROOF_M2,
        sanctioned_load_kw=SANCTIONED_KW,
    )
    result = size_system(inputs)

    print("=== Sizing (85% offset) ===")
    print(f"annual consumption    : {inputs.annual_consumption_kwh:,.0f} kWh")
    print(f"S_demand              : {result.demand_kwp:.2f} kWp")
    print(f"S_roof                : {result.roof_kwp:.2f} kWp")
    print(f"S_final               : {result.final_kwp:.2f} kWp ({result.limiting_factor})")
    print(f"specific yield        : {result.specific_yield_kwh_per_kwp:,.0f} kWh/kWp/yr")
    print(f"expected year-1 gen   : {result.expected_annual_generation_kwh:,.0f} kWh")
    print(f"flags                 : {', '.join(result.flags) or 'none'}")

    print()
    print("=== 25-year forecast, 3 kWp Mono PERC ===")
    forecasts = scenario_forecasts(3.0, inputs.psh, inputs.pr, get_preset("mono_perc"))
    for name, forecast in forecasts.items():
        print(
            f"{name:<13}: E1={forecast.first_year_energy_kwh:,.0f} kWh, "
            f"25-yr={forecast.lifetime_energy_kwh:,.0f} kWh, "
            f"retention@25={forecast.year25_retention_vs_nameplate:.1%}"
        )

    print()
    print("=== Economics, 3 kWp Mono PERC, 7 kW sanctioned load ===")
    schedule = generation_schedule(3.0, inputs.psh, inputs.pr, get_preset("mono_perc"))
    economics = run_financial_model(
        FinancialAssumptions(
            system_kwp=3.0,
            annual_consumption_kwh=inputs.annual_consumption_kwh,
            generation_kwh_by_year=schedule,
            load_kw=SANCTIONED_KW,
        )
    )
    print(f"subsidy                : Rs {economics.subsidy_inr:,.0f}")
    print(f"net capex after subsidy: Rs {economics.net_capex_inr:,.0f}")
    print(f"payback                : {economics.payback_years:.1f} years")
    print(f"25-yr NPV @ 7%         : Rs {economics.npv_inr:,.0f}")
    print(f"IRR                    : {economics.irr:.1%}")
    print(f"LCOE                   : Rs {economics.lcoe_inr_per_kwh:.2f}/kWh")
    print(f"25-yr cumulative cash  : Rs {economics.final_cumulative_inr:,.0f}")


if __name__ == "__main__":
    main()
