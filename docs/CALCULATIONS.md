# How everything is calculated

This is the narrative version of the model. The compact register with every
formula ID, its source and its code location is
[`FORMULAS.md`](FORMULAS.md).

All formulas are implemented in `core/` and covered by tests.

---

## 1. Solar resource and the PSH/PR contract

Vadodara's solar resource comes from the **NASA POWER** 2001-2025 climatology
at 22.31 N, 73.18 E, parameter `ALLSKY_SFC_SW_DWN` (global horizontal
irradiance):

```
5.41 kWh/m2/day annual average  =  5.41 peak sun hours (PSH)
```

A peak sun hour is one hour at the standard-test irradiance of 1 kW/m2, so
kWh/m2/day and PSH are numerically identical (`core/units.py`).

**Contract:** PSH is always *horizontal* GHI. The ~5% gain from tilting the
array is absorbed into the performance ratio (PR). If anyone switches to
plane-of-array PSH, PR must be recalibrated at the same time or every
estimate jumps by ~5-7%.

```
specific yield (kWh/kWp/yr) = PSH x 365 x PR          (F1)
```

With PSH 5.41 and PR 0.76: `5.41 x 365 x 0.76 = 1,501 kWh/kWp/yr`. With the
field-calibrated PR 0.70: `1,382 kWh/kWp/yr`. The researched benchmark range
for Vadodara is 1,450-1,720, so both sit inside the uncertainty band, the
calibrated one at the conservative end.

---

## 2. System sizing

```
S_demand = Annual kWh x target offset / (365 x PSH x PR)     (F2)
S_roof   = shadow-free roof area / area per kWp               (F3)
S_final  = min(S_demand, S_roof)
```

`area per kWp` is 6.5-7.5 m2 for modern modules (including tilt row spacing);
the default is 7.0. The subsidy-optimal size is a separate display: 3.0 kWp
(the PM Surya Ghar cap) and, where the state top-up is confirmed,
2.18 kWp.

### Worked example (defaults)

Inputs: 379.25 kWh/month, roof 105.88 m2, 85% offset, PSH 5.41, PR 0.70,
7.0 m2/kWp.

```
Annual        = 379.25 x 12               = 4,551 kWh
Denominator   = 365 x 5.41 x 0.70         = 1,382.26
S_demand      = 4,551 x 0.85 / 1,382.26   = 2.80 kWp
S_roof        = 105.88 / 7.0              = 15.13 kWp
S_final       = min(2.80, 15.13)          = 2.80 kWp  (demand-limited)
```

Why 80-90% offset rather than 100%: a self-consumed unit avoids the marginal
slab rate (Rs 6.58-9.15), while a surplus unit is paid only Rs 2.25. The app
still allows 100%.

### Positive offset: selling extra units to MGVCL (opt-in)

A household can choose to size above 100 % (110, 125 or 150 %) and sell the
extra units. Nothing in the formulas changes: F2 is evaluated with
`offset > 1`, F3 still caps the size by the roof, and the monthly netting
(F12) already pays `max(generation - consumption, 0) x Rs 2.25` for each
month's surplus. What changes is that the best-value sweep (F32) runs 50-150 %
and the advice swaps the "you may be oversizing" warning for notes on how
little exported units earn and on getting the sale terms in writing.

```
300 kWh/month, 150 m2 roof, base case     100 %      125 %
system size                               2.6 kWp    3.3 kWp
units sold in year 1                      ~290 kWh   ~850 kWh
income from selling, year 1               ~Rs 660    ~Rs 1,910
payback                                   3.2 years  3.9 years
```

Selling pays Rs 2.25 where a self-used unit saves the marginal rate (about
Rs 6-9), so each extra unit earns roughly a quarter to a third of what a self-used unit saves. The app shows the
units sold, the income and its share of the yearly saving on the Money tab so
the user can see whether the larger system is worth it.

---

## 3. Degradation and panel lifetime

The yield model is the standard first-year loss plus a compounding annual
loss:

```
E1 = S x PSH x 365 x PR x (1 - d1)               (F4)
Ey = E1 x (1 - d)^(y-1),  y = 2..25               (F5)
sum(Ey) = E1 x (1 - (1-d)^25) / d                 (F6)
R_y = (1 - d1) x (1 - d)^(y-1)                    (F7)
```

Presets (`core/degradation.py`):

| Technology | d1 | d (base) | Warranty at year 25 |
|---|---|---|---|
| Mono PERC | 2.0% | 0.65% | ~85% |
| TOPCon | 1.0% | 0.60% | ~87% |
| HJT | 0.8% | 0.55% | ~92% |
| Poly | 2.0% | 0.75% | ~80% |
| Unknown | 1.5% | 0.65% | ~85% |

Scenario band: optimistic 0.45%, base 0.60%, conservative 0.90%/yr.

### Why these numbers (and not the datasheet alone)

Rahman et al. (2023, *Energies* 16, 3706, doi:10.3390/en16093706) review the
degradation literature:

- recent studies report **0.6-0.7%/yr** typical;
- NREL data for aged mono/poly modules is **0.7-1%/yr**;
- field studies across climates range **-0.8 to -4.9%/yr**;
- 28-year-old mono-Si modules in India measured **-1.4%/yr**;
- the aging factors are dust, discoloration, cracks/hot spots, delamination,
  temperature and humidity - with reported maximum-power impacts of 24.6%
  (discoloration), 9.5% (delamination), 5.88% (dust, efficiency), 2.5% (cracks,
  PR), 0.5%/C (temperature) and 36.22% (humidity) in its Table 7.

So the warranty rate is a *floor*, not an expectation; the app shows the
warranty floor as a dashed line and the base/conservative curves above it.

### Three different "lives" - the app shows all three

1. **Warranty (25 years):** the manufacturer guarantees 80-92% output.
2. **Expected module life (25-30+ years):** panels keep producing past the
   warranty with declining output.
3. **Inverter life (10-15 years):** the first major replacement, included in
   year 12 of every financial projection.

### Worked example

3 kWp Mono PERC, PSH 5.41, PR 0.76:

```
E1  = 3 x 5.41 x 365 x 0.76 x 0.98 = 4,412 kWh
Y25 = 4,412 x 0.9935^24            = 3,773 kWh
R25 = 0.98 x 0.9935^24             = 83.8% of nameplate
```

---

## 4. Performance-ratio calibration (survey)

Per site (`survey/calibration.py`):

```
PR_energy = (lifetime_kWh / age) / (P_dc x 365 x PSH)     (F25)
PR_snap   = P_ac / (P_dc x POA/1000)                       (F26)
PR_temp   = PR_snap / (1 + gamma x (T_cell - 25))          (F27)
```

`gamma` is the datasheet temperature coefficient in fraction/°C (e.g.
-0.0042/°C for -0.42%/°C). Snapshot readings are only used when POA ≥ 400 W/m2.
A site is flagged when the two PRs differ by more than 0.10, when PR is outside
0.50-1.05, or at low irradiance.

Aggregation: median, IQR and a 10,000-sample bootstrap 95% CI of the median.
The app default:

```
PR_default = clamp(median + 0.03, 0.65, 0.82)               (F28)
```

The +0.03 converts a median measured on ~5-year-old systems to a new-system
estimate (research recommendation +0.02-0.04, cap 0.82).

### Results on the 23 Phase 1 sites

```
median 0.669   IQR 0.535-0.729   95% CI 0.537-0.712
default 0.70   (13 of 23 usable; 21 flagged)
```

### Worked example (site 23000008)

```
10 x 330 Wp = 3.3 kWp, lifetime 34,026 kWh, age 7
annual  = 34,026 / 7 = 4,861 kWh  ->  1,473 kWh/kWp/yr
PR_energy = 1,473 / (365 x 5.41) = 0.746
PR_snap   = 1.86 / (3.3 x 0.708) = 0.796
PR_temp   = 0.796 / (1 - 0.0042 x (36.4 - 25)) = 0.836
gap 0.09 < 0.10  -> no mismatch flag
```

Degradation is deliberately **not** fitted from the age-vs-PR cross-section:
age is confounded with technology, soiling and installation year.

---

## 5. MGVCL tariff

FY2026-27 urban residential (RGP), `core/tariff.py`:

```
energy: 0-50 @ 3.05 | 51-100 @ 3.50 | 101-250 @ 4.15 | 251+ @ 5.20   (F8)
fixed : <=2 kW 15 | 2-4 kW 25 | 4-6 kW 45 | >6 kW 70  per month      (F9)
FPPPA : 2.45/unit + 3.99% of energy charge                          (F10)
duty  : 15% of (energy + FPPPA)                                     (F11)
```

### Worked example: 300 units, 3 kW load

```
energy = 50x3.05 + 50x3.50 + 150x4.15 + 50x5.20 = 1,210.00
FPPPA  = 300x2.45 + 0.0399x1,210                  =   783.28
duty   = 0.15 x (1,210 + 783.28)                   =   298.99
fixed  = 25
total  = 2,317.27
```

The **marginal** rate - what the next self-consumed unit is worth - is
`(slab x 1.0399 + 2.45) x 1.15`: Rs 6.46 / 6.90 / 7.67 / 9.04 for the four
slabs. The app uses the marginal rate, not the average.

---

## 6. Net metering and annual savings

Gujarat nets imports and exports **per billing cycle**:

```
self     = min(gen, cons)
surplus  = max(gen - cons, 0)
bill_after = bill(max(cons - gen, 0))          # fixed charges stay
export income = surplus x 2.25
savings  = bill_before - bill_after + export income     (F12)
annual   = sum of the 12 months                         (F13)
```

Generation is spread by the NASA POWER monthly shape; consumption is spread
evenly unless a monthly profile is supplied.

### Worked example: 100 kWh consumed, 400 kWh generated

```
bill before = 698.41
net import  = 0        -> bill after = fixed = 25.00
surplus     = 300     -> export income = 300 x 2.25 = 675.00
savings     = 698.41 - 25.00 + 675.00 = 1,348.41
```

The surplus rate (Rs 2.25) is why oversizing is expensive and why the app
warns when a system produces more than the house uses.

---

## 7. Subsidy

PM Surya Ghar (F18):

```
1 kW -> 30,000   |   2 kW -> 60,000
3 kW -> 78,000   |   4-10 kW -> 78,000 (cap)
2.8 kW -> 60,000 + 18,000 x 0.8 = 74,400
```

Zero marginal subsidy above 3 kW.

---

## 8. Payback, NPV, IRR and LCOE

The yearly cash flow is `savings - O&M - inverter replacement`; the net
investment is `cost - subsidy`.

```
payback: n + (capex - cumulative_n) / cash_flow_(n+1)   (F14)
NPV    : -capex + sum(CF_y / (1+r)^y)                    (F15)
IRR    : r where NPV(r) = 0                              (F16)
LCOE   : discounted(capex + O&M + inverter) / discounted(energy)  (F17)
```

Defaults: capex Rs 60,000/kWp, O&M Rs 4,000/yr from year 6, inverter
Rs 25,000 in year 12, tariff escalation 3%/yr, discount 7%.

---

## 9. Load shifting

> **Caveat.** F19-F24 below credit every moved unit with the avoided Rs 2.25 export. That is the value under *hourly* settlement (net billing). Under Gujarat's billing-cycle net metering, timing alone does not change the monthly bill. The load shifting guide (`docs/LOAD-SHIFTING.md`) reports both cases; in the app, the older figure is labelled as the hourly-billing case.

Under monthly net metering, shifting an appliance into the solar window only
changes the bill when it (a) avoids an export at Rs 2.25 by self-consuming a
unit worth the marginal rate, or (b) earns the smart-meter ToU concession
(Rs 0.60/unit, 11:00-17:00).

```
shiftable/day = sum(uses/day x kWh/use x share)          (F19)
annual shifted = shiftable/day x 365                     (F20)
annual export = sum(max(G x share_m - C/12, 0))          (F21)
avoided = min(annual shifted, annual export)             (F22)
value = avoided x (marginal - export)
        + (annual shifted - avoided) x ToU               (F23)
```

### Worked example

EV: 7.5 kWh/use, 0.3 uses/day, 10% shifted -> 0.225 kWh/day -> 82.1 kWh/yr.

- If it avoids export: `82.1 x (8.00 - 2.25) = Rs 472/yr`.
- If there is no surplus and no smart meter: `Rs 0`.
- With a smart meter and no surplus: `82.1 x 0.60 = Rs 49/yr`.

This is why the app does not promise the "22% bill reduction" headline - it
computes the value for your case.

### Hour-by-hour plan (F34-F38)

The monthly model above says *how much* shifting is worth but not *when* to
run each appliance. `core/load_profile.py` adds that, using a typical
daytime demand curve and a sunny-day solar curve for 6 AM-6 PM:

```
demand_h  = daily use x 40 % x weight_h                  (F34)
solar_h   = daily solar output x shape_h                 (F35)
headroom  = max(solar_h - demand_h, 0), 10 AM-2 PM       (F36)
place each appliance, biggest first, into the hours
with the most headroom; report what does not fit         (F37)
solar used at home = sum(min(solar_h, demand_h)) / sum(solar_h)   (F38)
```

The daily solar output is this system's own forecast for the chosen period
(whole year, summer, monsoon or winter), and the energy placed comes from the
appliances the user picked, so the plan changes when the panel size, the month
or the appliances change. It reports energy and timing only. A shifted unit is
only worth money when it would otherwise be exported at Rs 2.25 (or earns the
ToU concession), which is what F19-F24 value, so that figure stays the single
source of the rupee number.

The hourly shapes and the 40 % daytime share are adapted from the partner
team's prototype (`solar_load_shifting_app`). The shift share of that prototype
(a fixed 10.7 % of consumption) was replaced by the appliance model.

---

## 10. Panel technology recommendation

Weighted matrix (F29):

| Factor | Weight | How it is scored |
|---|---|---|
| Roof fit | 0.25 | roof area / (required kWp x m2 per kWp), capped at 1 |
| Budget | 0.20 | inverse relative cost index |
| Shading | 0.15 | bifacial penalised by shading severity; others equal |
| Albedo/mounting | 0.10 | bifacial: 0.2 + 0.6 x normalised albedo; others neutral |
| Temperature | 0.10 | datasheet coefficient mapped -0.42 -> 0, -0.24 -> 1 |
| Degradation | 0.10 | annual rate mapped 0.75% -> 0, 0.50% -> 1 |
| Target offset | 0.10 | year-25 retention, stronger when the target offset is high |

The UI shows the winner, the runner-up, the weakest factor and the full
matrix. It is decision support: 20 unlabelled records cannot train a model,
and "what was installed" is a choice, not a label.

---

## 11. Hardware recommendations and best-value offset

### Panel count (F30)

```
N = ceil(S_final x 1000 / W_module)
actual DC = N x W_module / 1000
roof used = actual DC x area per kWp
```

Standard residential sizes are 540, 550, 580 and 590 Wp. Example: 2.80 kWp
with 580 Wp panels -> `ceil(2800/580) = 5` panels -> 2.90 kWp, about 20.3 m2.
The app marks the option with the fewest panels that still fits the roof.

### Inverter (F31)

```
P_ac = smallest standard size >= P_dc / 1.25
DC/AC = P_dc / P_ac
```

Standard sizes: 1.5, 2, 2.5, 3, 3.3, 4, 5, 6, 8, 10 kW. Example:
`2.80 / 1.25 = 2.24 -> 2.5 kW`, DC/AC = 1.12. Match the inverter phase to the
MGVCL connection.

### Best-value offset (F32)

For each target offset from 50% to 100% (5% steps; to 150% in positive-offset mode) the app re-runs the whole
chain - sizing (F2-F3), 25-year yield (F4-F6), monthly netting, subsidy and
NPV (F12-F16) - and reports the offset with the highest NPV. This is why
"install as much as possible" is not automatically the best advice: past the
3 kWp subsidy cap and into monthly surplus (valued at Rs 2.25), extra capacity
often lowers NPV.

### Practical advice (F33)

Conditional items fire from the result: shade survey, roof is the limit,
sanctioned-load increase, likely oversizing, offset above 90% (replaced by
selling-surplus notes in positive-offset mode), bifacial on a
dark roof, long payback. Always-on items cover dry-season cleaning, subsidy
and net-metering paperwork, keeping nameplate documents, and the fact that a
grid-tied inverter gives no backup without a battery.

## 12. What the model does not claim

- Metered hourly load matching or battery dispatch. The money model is a
  monthly energy balance; the hourly plan is a typical-day estimate of timing,
  not a measurement of the home.
- A measured degradation rate for a specific roof.
- Exact loss attribution from a single snapshot (only bands).
- Fault diagnosis (hot spots, PID, micro-cracks) from a survey reading.
- Guaranteed savings, financing terms, tax or loan interest.
- Gujarati OCR accuracy: the parser keys off English labels and numerals.

## 13. References

1. Rahman, T. et al. *Investigation of Degradation of Solar Photovoltaics: A
   Review of Aging Factors, Impacts, and Future Directions toward Sustainable
   Energy Management.* Energies 2023, 16, 3706.
   <https://doi.org/10.3390/en16093706>
2. GERC MGVCL Tariff Order FY2026-27 (effective 1 April 2026).
3. GERC Net Metering / Grid Interactive DRES Regulations (2016, Fourth
   Amendment 2024, 2026 regulations).
4. MNRE, PM Surya Ghar: Muft Bijli Yojana - CFA guidelines.
5. NASA POWER climatology, 22.31 N / 73.18 E, 2001-2025.
6. Valerino et al., *Solar Energy* 2020 - soiling in Gujarat (IIT Gandhinagar).
7. NREL PV Lifetime Project; Jordan & Kurtz degradation meta-analysis.
8. Full research reports: [`../research/`](../research/).
