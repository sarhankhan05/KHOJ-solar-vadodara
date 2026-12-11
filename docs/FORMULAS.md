# Formula register

Every calculation in the app must appear here with its expression, its source
and where it is implemented. If a formula is not in this table, it does not
belong in the code.

## 1. Implemented formulas

| # | Quantity | Formula | Source | Code |
|---|---|---|---|---|
| F1 | Specific yield (kWh/kWp/yr) | `Y = PSH x 365 x PR` | Project brief; PSH from NASA POWER 2001-2025; PR from the 20-site survey calibration | `core/sizing.py::specific_yield_kwh_per_kwp` |
| F2 | Demand-driven size (kWp) | `S_demand = E_annual x f_offset / (365 x PSH x PR)`; `f_offset` is 0-1, or up to 1.5 only when `allow_surplus` (sell extra units to MGVCL) is on | Project brief, "Core Mathematical Architecture for Tool" slide | `core/sizing.py::size_system` |
| F3 | Roof-constrained size (kWp) | `S_roof = A_shadow_free / a_kWp`, `a_kWp` in 6.5-7.5 m2/kWp | Project brief; domain research (CONSOLIDATED-RESEARCH-PLAN section 2) | `core/sizing.py::size_system` |
| F4 | First-year energy (kWh) | `E1 = S x PSH x 365 x PR x (1 - d1)` | Project brief, "25-Year Generation Forecast" slide | `core/degradation.py::first_year_energy_kwh` |
| F5 | Year-y energy (kWh) | `Ey = E1 x (1 - d)^(y-1)`, `y = 2..25` | Project brief; degradation is a compounding annual loss (Rahman et al. 2023) | `core/degradation.py::year_energy_kwh` |
| F6 | Lifetime energy (kWh) | `sum(Ey, y=1..n) = E1 x (1 - (1-d)^n) / d` for `d > 0`; `E1 x n` for `d = 0` | Closed-form geometric series of F5 | `core/degradation.py::lifetime_energy_kwh` |
| F7 | Nameplate retention | `R_y = (1 - d1) x (1 - d)^(y-1)` | Derived from F4/F5 | `core/degradation.py::nameplate_retention` |
| F8 | Energy charge | Telescopic slabs: 50 kWh at Rs 3.05, next 50 at Rs 3.50, next 150 at Rs 4.15, rest at Rs 5.20 | GERC MGVCL Tariff Order FY2026-27 | `core/tariff.py::energy_charge_inr` |
| F9 | Fixed charge | Rs 15 / 25 / 45 / 70 per month for <=2 / 2-4 / 4-6 / >6 kW | GERC FY2026-27 | `core/tariff.py::fixed_charge_inr` |
| F10 | FPPPA | `2.45 x kWh + 3.99 % x energy_charge` | GERC FY2026-27 (quarterly rate) | `core/tariff.py::bill_breakdown` |
| F11 | Electricity duty | `15 % x (energy + FPPPA)` | GERC FY2026-27, urban | `core/tariff.py::bill_breakdown` |
| F12 | Monthly net metering | `savings = bill_before - bill_after + surplus x export_rate` | GERC net-metering regulations; Rs 2.25 surplus rate | `core/finance.py::net_metering_month` |
| F13 | Annual savings | `sum` of the 12 monthly savings | Derived from F12 | `core/finance.py::annual_savings_inr` |
| F14 | Payback | `n + (capex - cumulative_n) / cash_flow_(n+1)` at first non-negative balance | Standard engineering economics | `core/finance.py::payback_years` |
| F15 | NPV | `-capex + sum(CF_y / (1+r)^y)` | Standard discounted cash flow | `core/finance.py::npv_inr` |
| F16 | IRR | `r` such that `NPV(r) = 0` (bisection) | Standard | `core/finance.py::irr` |
| F17 | LCOE | `discounted(capex + O&M + inverter) / discounted energy` | Standard | `core/finance.py::run_financial_model` |
| F18 | Subsidy | `30,000 x kW` for first 2 kW + `18,000 x (kW - 2)` for 3rd kW, cap `78,000` | PM Surya Ghar CFA guidelines (MNRE) | `core/finance.py::central_subsidy_inr` |
| F19 | Shiftable energy per day | `sum(uses/day x kWh/use x shift_share)` | Appliance library in `core/load_shift.py` | `core/load_shift.py::shiftable_kwh_per_day` |
| F20 | Annual shifted energy | `F19 x 365` | Derived | `core/load_shift.py::estimate_load_shift` |
| F21 | Annual export | `sum(max(G x share_m - C/12, 0))` over months | Monthly netting (GERC) + NASA POWER seasonal shape | `core/load_shift.py::annual_export_kwh` |
| F22 | Avoided export | `min(F20, F21)` | Derived | `core/load_shift.py::estimate_load_shift` |
| F23 | Load-shift value | `avoided x (marginal - export) + (F20 - avoided) x ToU` | Marginal slab (GERC), Rs 2.25 surplus, Rs 0.60 ToU | `core/load_shift.py::estimate_load_shift` |
| F24 | Bill reduction | `value / baseline_annual_bill` | Derived | `core/load_shift.py::estimate_load_shift` |
| F25 | Energy-based PR | `PR_energy = (lifetime_kWh / age) / (P_dc x 365 x PSH)` | Survey calibration method (project research, section 4.3) | `survey/calibration.py::site_metrics` |
| F26 | Snapshot PR | `PR_snap = P_ac / (P_dc x POA/1000)` | Same; only for POA >= 400 W/m2 | `survey/calibration.py::site_metrics` |
| F27 | Temperature-corrected PR | `PR_temp = PR_snap / (1 + gamma x (T_cell - 25))` | Same; `gamma` from the datasheet | `survey/calibration.py::site_metrics` |
| F28 | Calibrated PR default | `clamp(median(PR_energy) + 0.03, 0.65, 0.82)` | Project research section 4.3 (+0.02-0.04 for a new system, cap 0.82) | `survey/calibration.py::calibrate` |
| F29 | Technology match | `match = sum(w_i x s_i)` with weights roof 0.25, budget 0.20, shading 0.15, albedo 0.10, temperature 0.10, degradation 0.10, offset 0.10 | AI research report (weighted matrix) | `core/recommend.py::score_panels` |
| F30 | Panel count | `N = ceil(S x 1000 / W_module)`; actual DC `N x W / 1000`; roof used `actual DC x m2/kWp` | Standard module sizes (540/550/580/590 Wp) | `core/design.py::module_options` |
| F31 | Inverter size | `P_ac = smallest standard size >= P_dc / 1.25` | Normal DC/AC ratio 1.1-1.3 for Indian rooftops | `core/design.py::recommend_inverter` |
| F32 | Best-value offset | Evaluate F15 for each offset in 0.50-1.00 (step 0.05), take the maximum; 0.50-1.50 in positive-offset mode | Derived from F2-F16 | `core/design.py::optimise_offset` |
| F33 | Practical advice | Conditional rules (shade, roof limit, load, surplus, offset, bifacial, payback) + always-on cleaning/process items | Domain research | `core/design.py::build_advice` |
| F34 | Daytime demand per hour | `d_h = D x 0.40 x w_h / sum(w)` for the 12 hours 6 AM-6 PM | Typical daytime shape adapted from the partner team's `solar_load_shifting_app` prototype; 40 % daytime share is an assumption | `core/load_profile.py::build_profile` |
| F35 | Solar per hour | `s_h = G x shape_h / sum(shape)` with `G` the average daily generation of the chosen period (year or month, from the F4-F6 forecast and the NASA monthly shape) | Same prototype's sunny-day shape, scaled to this system's own forecast | `core/load_profile.py::build_profile` |
| F36 | Solar headroom | `max(s_h - d_h, 0)` inside the 10 AM-2 PM window | Derived | `core/load_profile.py::build_profile` |
| F37 | Placement of shifted loads | Largest appliance first; each fills the hours with the most headroom; energy that does not fit is reported as unplaced | Derived; shiftable kWh per appliance is F19 | `core/load_profile.py::build_profile` |
| F38 | Self-consumption | `sum(min(s_h, demand_h)) / sum(s_h)` before and after F37 | Derived | `core/load_profile.py::build_profile` |

F39-F52 (the load shifting guide: day model, shiftable share, best start, net-billing and net-metering value, loss energy, willingness sweep) are defined in `docs/LOAD-SHIFTING.md`, which also explains why moving a lossless load leaves the monthly net-metering bill unchanged.

F34-F38 describe timing and energy only. The rupee value of load shifting is
F19-F24; the hourly plan deliberately never produces a second money figure.

## 2. Reference-only formulas (documented, not used for annual yield)

| # | Quantity | Formula | Source | Note |
|---|---|---|---|---|
| R1 | Double-diode cell model | `I = Iph - Is1[exp((V+IRs)/Vt) - 1] - Is2[exp((V+IRs)/(A Vt))] - (V+IRs)/Rp`, `Vt = kT/e` | Rahman et al. 2023, Energies 16, 3706, Eq. (1)-(2) | Device-level IV curve; out of scope for the annual energy model |
| R2 | Cell temperature loss | `dP/P ~= gamma x (Tcell - 25 C)` | Datasheet `gamma`; Rahman et al. 2023 section 4.2 | Planned for `core/losses.py` (PR decomposition) |

## 3. Degradation evidence behind the presets

Primary reference:

> Rahman, T.; Mansur, A.A.; Hossain Lipu, M.S.; Rahman, M.S.; Ashique, R.H.;
> Houran, M.A.; Elavarasan, R.M.; Hossain, E. *Investigation of Degradation of
> Solar Photovoltaics: A Review of Aging Factors, Impacts, and Future
> Directions toward Sustainable Energy Management.* Energies 2023, 16, 3706.
> https://doi.org/10.3390/en16093706

| Claim | Value | Where in the paper |
|---|---|---|
| Typical degradation rate | 0.6-0.7 %/yr | Section 1 |
| Aged mono/polycrystalline modules (NREL) | 0.7-1 %/yr | Section 3 |
| Field studies across climates | -0.8 to -4.9 %/yr | Table 2 |
| India, 28-year mono-Si modules | -1.4 %/yr | Table 2 |
| Aging factors reviewed | dust, discoloration, cracks/hotspots, delamination, temperature, humidity | Sections 3.1-3.5 |
| Reported max-power impacts | dust 5.88 % (efficiency), discoloration 24.6 %, delamination 9.50 %, hotspot 1.45 %, crack 2.5 % (PR), temperature 0.5 %/C, humidity 36.22 % | Table 7 |
| Module life expectancy | 20-30 years | Section 4.1 |

How the app uses this evidence:

- `d1` (first-year loss) and `d` (annual) come from technology presets
  (warranty floors) plus a hot-climate adjustment. The presets are deliberately
  on the conservative side of the warranty: Rahman et al. show field rates in
  hot climates well above datasheet values.
- Soiling is modelled separately as a monthly loss factor, not folded into
  `d`, so it is not counted twice (the paper lists dust as a major aging
  factor, but it is reversible through cleaning).
- Humidity, discoloration, hot spots, cracks and delamination are the reasons
  the "conservative" scenario exists; they are not separately simulated from
  a one-time survey snapshot.

## 4. Constants and their sources

| Constant | Value | Source |
|---|---|---|
| PSH annual (horizontal GHI) | 5.41 kWh/m2/day | NASA POWER climatology 2001-2025, fetched 6 Dec 2026 (`core/irradiance.py`) |
| PSH cross-check | 5.55 kWh/m2/day | IMD Baroda (domain research report) |
| PR default | 0.76 (range 0.72-0.80) | Design PR Gujarat 0.75-0.80; example 7-year site implies 0.746 |
| Area per kWp | 6.5-7.5 m2/kWp | Domain research (module dimensions + row spacing) |
| Central subsidy | Rs 30,000/kW for 2 kW + Rs 18,000 for 3rd kW, cap Rs 78,000 | PM Surya Ghar CFA guidelines |
| Subsidy cap | 3 kWp | Same |
