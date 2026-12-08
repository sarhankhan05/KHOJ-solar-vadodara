# Domain Research: Residential Rooftop Solar in Vadodara, Gujarat

**Project:** Mapping Vadodara's Solar Potential and Community Opportunities
**Scope:** Residential houses only, MGVCL service area, Vadodara (22.31 N, 73.18 E)
**Prepared:** December 2026 (for a student project; figures are current as of the 2026 sources cited)

---

## 0. How to read this report

- Every number is either (a) sourced from a cited document, (b) explicitly marked **derived** (arithmetic on sourced numbers), or (c) marked **estimate** (engineering judgement, to be validated in Phase 1 field work).
- Where sources disagree, the range is shown rather than a single number.
- Policy figures (tariff, subsidy, net metering) change often and are the most perishable part of this report. Re-verify them on `mgvcl.com`, `gercin.org` and `pmsuryaghar.gov.in` before submission.

---

## 1. Executive summary - the ten numbers that matter

1. **Vadodara solar resource:** about **5.55 kWh/m2/day** horizontal GHI (IMD long-term average, Baroda station, derived by converting 19.97 MJ/m2/day), and about **5.9 peak sun hours (PSH)/day at the 27-degree optimum tilt** (PVGIS via Solarific). At the 12-15 degree tilt typical of residential roofs, plan on **5.6-5.7 PSH**.
2. **Realistic specific yield:** **1,450-1,720 kWh/kWp/year**, central value about **1,580 kWh/kWp/year** at PR 0.76. Global Solar Atlas gives 1,701 kWh/kWp/yr for Gujarat at optimum tilt; a real 7-year-old 3.3 kWp Vadodara system in the project's own record averaged **1,473 kWh/kWp/yr**.
3. **Monsoon seasonality is large:** July generates roughly **49% of March** (about 78 vs 161 kWh per kWp per month, PVGIS). July and August have only 4.4-4.5 sunshine hours/day against 10.9 in May.
4. **Heat loses 12-17%** of output on May afternoons: cell temperature runs 25-35 C above ambient, and a -0.42%/C module loses 16.8% at 65 C, while a -0.29%/C TOPCon loses 11.6%.
5. **Soiling is the largest controllable loss:** measured Gujarat rate **0.37 +/- 0.09%/day** of dry weather (IIT Gandhinagar field study). With monthly dry-season cleaning, annual loss is about **2.5-4%**; quarterly cleaning about **6-9%**; no cleaning **12-18%+**.
6. **Degradation is faster in hot climates:** All-India Survey average for c-Si is **0.8-0.9%/yr**; hot-climate modules had about **3x** the median degradation of non-hot climates. Warranties (PERC 0.55%, TOPCon 0.40%, HJT 0.25-0.38%) are optimistic relative to field data.
7. **MGVCL retail tariff (FY 2026-27):** RGP slabs **Rs 3.05 / 3.50 / 4.15 / 5.20 per unit**, fixed charge **Rs 15-70/month**, plus **FPPAS Rs 2.45/unit + 3.99%** and **15% electricity duty**. All-in average is about **Rs 7.0-8.7/unit**; the marginal avoided rate is about **Rs 6.6-9.2/unit**.
8. **Surplus export is worth only Rs 2.25/unit** (first 5 years, then 75% of a GUVNL bid average). Net metering offsets imports at retail within a billing cycle, so only the **monthly surplus** earns Rs 2.25. Oversizing is therefore expensive.
9. **Subsidy:** PM Surya Ghar pays Rs 30,000/kW for the first 2 kW plus Rs 18,000 for the 3rd kW, capped at **Rs 78,000**. A Gujarat state top-up (announced Oct 2026) applies only up to **2.18 kWp** and has a 3-year capacity lock-in - so 2.18 kWp can be subsidised better than 3 kW.
10. **Installed cost:** roughly **Rs 50,000-75,000/kW** for 1-3 kW and **Rs 45,000-65,000/kW** for 5-10 kW (MNRE benchmark is Rs 50,000/kW for the first 2 kW and Rs 45,000/kW beyond).

---

## 2. Vadodara solar resource and climate

### 2.1 Monthly climate and irradiance (IMD Baroda station, via CGWB report)

Solar radiation is the IMD long-term monthly mean in MJ/m2/day; the kWh/m2/day column is **derived** by dividing by 3.6.

| Month | GHI kWh/m2/day (derived) | Sunshine h/day | Avg max C | Avg min C | Humidity % | Rain mm |
|---|---|---|---|---|---|---|
| Jan | 4.79 | 9.1 | 30.3 | 12.0 | 50.0 | 1.2 |
| Feb | 5.58 | 9.7 | 33.0 | 13.8 | 43.0 | 0.6 |
| Mar | 6.43 | 10.2 | 37.1 | 18.4 | 36.5 | 2.2 |
| Apr | 7.15 | 10.8 | 40.2 | 22.9 | 36.5 | 0.9 |
| May | 7.33 | 10.9 | 40.9 | 26.5 | 44.5 | 4.4 |
| Jun | 5.73 | 7.1 | 37.1 | 27.0 | 63.5 | 146.8 |
| Jul | 4.59 | 4.4 | 32.7 | 25.7 | 80.0 | 297.6 |
| Aug | 4.53 | 4.5 | 31.5 | 25.0 | 82.0 | 284.7 |
| Sep | 5.24 | 6.9 | 33.2 | 24.3 | 74.5 | 141.7 |
| Oct | 5.62 | 9.3 | 36.0 | 21.3 | 58.0 | 22.0 |
| Nov | 5.01 | 9.4 | 34.3 | 16.7 | 52.5 | 16.2 |
| Dec | 4.58 | 9.1 | 31.2 | 13.4 | 55.0 | 4.4 |
| **Annual** | **5.55** | **8.45** | **34.8** | **20.6** | **56.3** | **922.7** |

Cross-check: annual GHI of 5.55 kWh/m2/day = 2,026 kWh/m2/yr, which matches Global Solar Atlas's 2,010 kWh/m2/yr for Ahmedabad within 1%. This is a strong consistency check.

### 2.2 Tilt, PSH and seasonality

- **Optimum fixed tilt: 27 degrees, facing south** (PVGIS via Solarific, measured from satellite records). The latitude-only rule gives 22.4 degrees, which is 4.6 degrees off - a concrete example of why latitude rules are not good enough.
- **PSH at optimum tilt: 5.9 h/day annually.** The monsoon low is real: July produces about 78 kWh/kWp/month against 161 in March (49%).
- **Monthly optimal tilt** swings from about 1 degree in June to about 46 degrees in December. Most residential roofs are fixed at 10-15 degrees, so they under-collect in winter and over-collect slightly in summer. Expect roughly 2-4% below optimum-tilt annual yield at 12-15 degrees (**estimate** - verify with PVGIS/PVWatts for the exact tilt).
- **Vadodara installer figure:** about 4.2 units/kW/day at 77% system performance on 5.4 kWh/m2/day flat GHI (NASA POWER 2001-2025).

### 2.3 DNI / DHI

No Vadodara-specific DNI/DHI long-term split was retrieved in this research. What is well established:

- GHI = DHI + DNI x cos(zenith).
- The diffuse fraction rises sharply in the monsoon (June-September) and is lowest in the clear winter/spring months.
- High diffuse share lowers the value of tracking and of high-tilt arrays, but a fixed rooftop still collects diffuse light; it is already inside the POA irradiance figure.
- Global Solar Atlas (Solargis) publishes GHI/DIF/DNI/PVOUT layers for the exact coordinate; pulling them is the cleanest way to close this gap.

### 2.4 Specific yield benchmarks

| Source | Value (kWh/kWp/yr) | Notes |
|---|---|---|
| Global Solar Atlas (via Qbits state table) | 1,701 | Ahmedabad reference, optimum tilt, PR modelled |
| Qbits Gujarat range at PR 0.78 | 1,570-1,710 | GHI 5.5-6.0 kWh/m2/day |
| Vikram Solar 270 kWp project, Vadodara GIDC | 1,595 | Real commercial rooftop project |
| Project field record (3.3 kWp, 7 yrs, 34,026 kWh) | 1,473 | **Derived**: 34,026 / (3.3 x 7); includes soiling, degradation, 12.8-degree tilt |
| Dediapada, Gujarat 35.2 kWp rooftop (2019-2022) | 1,437 | PR 0.70 measured |
| Underperforming 63 kWp plant, Vadodara (GIZ/PI Berlin study) | 927 | Shows how bad real installations get |

**Recommended app range:** 1,450-1,720 kWh/kWp/yr, central 1,580. The project's 3.3 kWp record at 1,473 is a useful "real-world" calibration point rather than a design target.

---

## 3. Climate stressors and their effect on yield and lifetime

| Stressor | Vadodara reality | Effect on yield | Effect on lifetime |
|---|---|---|---|
| Heat | May avg max 40.9 C, record 48.6 C (2016); April-June 40+ C | 12-17% loss at 65 C cell for PERC; 11-12% for TOPCon | Accelerates encapsulant yellowing, solder fatigue, LeTID |
| Monsoon humidity | RH 80-82% in Jul/Aug; 923 mm rain | Diffuse light, rain resets soiling; negligible permanent loss | PID risk at high string voltage; corrosion of junction boxes |
| Dust / soiling | Dry season Nov-May; 0.37-0.45%/day | Largest controllable loss (see 3.1) | Localised soiling can cause hotspots |
| Wind | 50-170 km/day monthly means | Cooling benefit, small | Structural loading only in storms |
| Rain | Jul 297.6 mm, Aug 284.7 mm | Nature's cleaning cycle; not reliable for sticky deposits | Water ingress if seals fail |
| Atmospheric haze | Winter/spring haze and smoke | Fewer clear-sky days in Dec-Feb | None significant |

### 3.1 Soiling

- **Measured Gujarat/Gandhinagar rate:** 0.37 +/- 0.09%/day (Valerino et al. 2020); another Gujarat dry-season study gives 0.45 +/- 0.10%/day. A Gandhinagar rooftop BAPV study found 0.39%/day in spring, 0.34%/day in winter, 0.24%/day in monsoon.
- After **7 days** without cleaning: about 3-5% loss. **30 days:** 10-15%. **90 days:** 15-25%.
- With **monthly dry-season cleaning**, annual loss is roughly 2.5-4%; with **quarterly cleaning**, 6-9%; **no cleaning**, 12-18%+ (HeavenGreen/Qbits synthesis; utility-scale studies report up to 30%).
- Monsoon rain resets much of it, but the first heavy rain can leave streaky deposits and dust lines at the bottom frame.
- **App implication:** soiling should be an explicit monthly factor tied to a cleaning schedule, not a hidden constant inside PR.

---

## 4. Roof albedo and bifacial gain

### 4.1 Albedo by roof material

| Roof surface | Solar reflectance (albedo) | Source |
|---|---|---|
| White cool-roof paint (fresh) | 0.75-0.88 | LBNL / cool-roof reviews |
| White waterproofing membrane | 0.65-0.85 | LBNL |
| China mosaic (white ceramic terrace) | 0.35-0.55 | Studio Matrx India guide |
| Terracotta / clay tile (unglazed red) | 0.25-0.40 | LBNL / cool-roof review |
| Bare RCC / plain grey cement | 0.20-0.35 | LBNL / Studio Matrx |
| Grey concrete tile | 0.18-0.25 | Cool-roof review |
| Metal sheet, unpainted | 0.20-0.60 (low emittance) | Cool-roof review |
| Metal roof, painted white | 0.60-0.75 | Cool-roof review |
| Dark/weathered surface | 0.10-0.25 | Studio Matrx |

Note that albedo falls as the roof weathers and collects dust, so a 0.8 white roof may be 0.5 after a year without cleaning.

### 4.2 What that means for bifacial gain

- Bifacial gain depends mostly on **installation geometry**, not the module: mounting height, tilt, spacing and albedo.
- **Residential rooftop, flush or low-mounted, dark roof:** 2-4% realistic.
- **Typical fixed-tilt ground mount:** 5-7%.
- **Elevated structure over white / high-albedo roof:** 8-12% and above. A cool-roof + bifacial experiment reported 8.6% higher yield than monofacial, and flat white roofs at 10-15 degree tilt with 150-300 mm standoff show about 5-12%.
- Bifaciality factors: mono PERC 0.70-0.80, TOPCon 0.80-0.85, HJT 0.90-0.95.
- IEA PVPS finds rear/front irradiance is roughly 50% of albedo for optimised installations; at 0.3 albedo that is only 15% rear/front before bifaciality.

**App recommendation:** default bifacial gain to **0%**, allow +2-4% for a bifacial module on a white/china-mosaic roof with elevated mounting, and never exceed 8% without a measured rear-side reading. A white cool roof's bigger, more certain benefit is lower indoor temperature (cool-roof literature reports 10-20% air-conditioning savings on the top floor), which belongs in a "community/comfort" note, not the yield formula.

---

## 5. MGVCL tariff, net metering and subsidy

### 5.1 Retail tariff (GERC order 25 March 2026, effective 1 April 2026)

MGVCL applies the same GERC schedule as the other three Gujarat DISCOMs. Urban residential = **RGP**; Gram Panchayat areas = **RGP Rural**.

| Monthly units | Urban (Rs/unit) | Rural (Rs/unit) |
|---|---|---|
| 0-50 | 3.05 | 2.65 |
| 51-100 | 3.50 | 3.10 |
| 101-250 | 4.15 | 3.75 |
| 251+ | 5.20 | 4.90 |

- **Fixed charge:** Rs 15 up to 2 kW, Rs 25 for 2-4 kW, Rs 45 for 4-6 kW, Rs 70 above 6 kW (Rs 5 for BPL).
- **FPPAS (fuel surcharge):** Rs 2.45/unit plus 3.99% of energy + fixed charge + base FPPAS (Jul-Sep 2026 figure; revised quarterly).
- **Electricity duty:** 15% urban, 7.5% rural.
- **Smart-meter ToU concession:** 60 paise/unit off for consumption 11:00-17:00.
- **All-in average:** about Rs 7.03/unit at 100 units, Rs 7.46 at 200, Rs 7.81 at 300, Rs 8.35 at 500 (CalcNetra, July-Sep 2026 FPPAS).
- **Marginal avoided rate per slab (derived):** Rs 6.58 / 7.12 / 7.89 / 9.15 per unit for the four slabs (energy + FPPAS + 3.99% + 15% duty, excluding fixed charge). The marginal rate is what each solar unit is actually worth, and it is not the average bill rate.

### 5.2 Net metering (GERC)

- Net metering is allowed from **1 kW to 1,000 kW**; residential consumers may install **irrespective of sanctioned load** (within the connection rules). The GERC **Grid Interactive DRES Regulations 2026** (Notification 11 of 2026, notified 30 Oct 2026) replace the 2016 net-metering regulations and offer net metering, net billing, group net metering, virtual net metering and gross metering.
- In each billing cycle, exported units are set off against imported units; the net import is billed at retail tariff. Exports **cannot** offset fixed charges, demand charges or government levies.
- Residual monthly surplus is a **deemed purchase by the DISCOM at Rs 2.25/kWh** (or the rate the Commission specifies). For residential, surplus in the first 5 years is Rs 2.25/unit; after that it is 75% of the simple average of recent GUVNL non-park solar bid tariffs. End-of-financial-year credits are paid to the consumer's bank within 30 days.
- Connectivity fee under the 2026 regulations: **Rs 1,500** for 1-6 kW, Rs 10,000 for 6-100 kW.
- Application path: GEDA registration -> Chief Electrical Inspector drawing approval -> DISCOM application -> technical feasibility -> connectivity agreement -> installation -> meter and commissioning certificate. Complete applications up to 10 kW are deemed accepted without a feasibility study, and a DISCOM that delays without cause owes at least Rs 500/day (2024 amendment timetable).

**Why this matters for sizing:** under net metering, a daytime-exported unit is worth the full retail rate as long as the household imports at least that much in the same month. Only the monthly surplus is worth Rs 2.25. A household that sizes at 100% of annual consumption but has a summer-heavy generation profile will still hit some monthly surplus.

### 5.3 Subsidy

**PM Surya Ghar: Muft Bijli Yojana (central):**

| System size | Central subsidy |
|---|---|
| 1 kW | Rs 30,000 |
| 2 kW | Rs 60,000 |
| 3 kW | Rs 78,000 |
| 4-10 kW | Rs 78,000 (capped) |

- Rs 30,000/kW for the first 2 kW, Rs 18,000 for the 3rd kW, nothing beyond 3 kW.
- Further-capacity subsidy: zero at the margin.
- Scheme closes **31 March 2027** per the portal countdown - a real deadline for this project's recommendations.

**Gujarat state top-up (announced October 2026, reported):**

- Only for systems of **installed DC capacity up to 2.18 kWp**, commissioned on or after 22 October 2026.
- Household pays **10% of benchmark cost** (5% for SC/ST); the state covers the rest after central subsidy.
- Benchmark cost: Rs 50,000/kW for the first 2 kW, Rs 45,000/kW beyond (MNRE benchmark basis).
- Reported maximum top-up: about **Rs 34,050** general / Rs 38,960 SC/ST at 2.18 kWp; about Rs 30,000-33,600 at 2 kW.
- **3-year lock-in** on adding more capacity if the top-up is taken.
- Sources disagree on exact combined figures (e.g., 2 kW total benefit reported as Rs 93,600-96,400). Treat these as reported until the official notification is checked with MGVCL.

**Subsidy sweet spot - key insight for the app:** at 2 kW, central Rs 60,000 + state about Rs 33,600 = about Rs 93,600 total. At 3 kW, central only = Rs 78,000. The 2.18 kWp system can therefore have a **lower net cost** than the 3 kW system, even though it generates less. A system sized purely by demand could miss this.

### 5.4 Sanctioned load

- Sanctioned load drives the **fixed charge band** (Rs 15/25/45/70) and the connection phase. Residential net metering is not capped by sanctioned load under the 2022 amendment, but the connection and inverter AC capacity still have to be technically compatible, and single-phase connections are typically limited to about 5-7 kW. The example record (7 kW sanctioned, 3-phase) is a realistic large-home case.
- The app should display sanctioned load next to S_demand and S_roof, but must not imply it is a hard cap on kWp. It is a billing/connection parameter and a practical inverter/phase check.

---

## 6. Costs, equipment and lifetimes

### 6.1 Installed costs (2026, residential on-grid, before subsidy)

| Size | Cost range | Per kW |
|---|---|---|
| 1 kW | Rs 55,000-1,05,000 | Rs 55,000-1,05,000 |
| 2-3 kW | Rs 1.10-2.25 lakh | Rs 50,000-85,000 |
| 5 kW | Rs 2.40-3.50 lakh | Rs 45,000-70,000 |
| 10 kW | Rs 4.50-6.50 lakh | Rs 45,000-65,000 |
| MNRE benchmark | 3 kW = Rs 1.45 lakh | Rs 50,000 (first 2 kW), Rs 45,000 beyond |

Post-subsidy 3 kW is about **Rs 72,000-1.47 lakh**. The benchmark is important: a quote far above it needs justification (premium module, raised structure, long cable run).

### 6.2 Module market and technology (India, 2026)

- **Brands:** Waaree (largest by capacity, Gujarat), Adani Solar (Mundra), Tata Power Solar, Vikram Solar, Premier Energies, RenewSys, Goldi Solar (Gujarat), Rayzon, Emmvee, Saatvik, Loom Solar.
- **Module-only price:** about Rs 22-35/W.
- **Technologies:** Mono PERC is still sold but TOPCon is now mainstream; HJT is a premium niche; bifacial glass-glass is standard for TOPCon. Bifaciality: PERC 0.70-0.80, TOPCon 0.80-0.85, HJT 0.90-0.95.
- **Efficiency:** 19-23%+ (about 21-22.5% typical residential TOPCon).
- **DCR/ALMM:** only domestic-content, ALMM List-I modules are eligible for the PM Surya Ghar subsidy. This is a hard gate, not a preference.
- **Warranties:** typical 12-year product + 25-30-year performance; TOPCon commonly 30 years to 87.4%, PERC 25 years to about 80-85%.

### 6.3 Inverter

- **String or hybrid inverter life:** 10-15 years; failures as early as year 8 in poorly ventilated hot locations. Microinverters last 15-25 years but are rare in India.
- **Residential replacement cost:** roughly Rs 15,000-40,000 for a 3-5 kW string inverter; plan a broader Rs 30,000-1,00,000 window in years 10-15 depending on size and brand.
- **Warranty:** commonly 5 years for imported string brands (Growatt, GoodWe, Solis, Deye), up to 10 years for some Indian brands.
- **One replacement in 25 years is the realistic base case.**

### 6.4 Other lifetime costs

- AMC from year 6: Rs 3,000-8,000/yr for 3-5 kW.
- Cleaning: Rs 500-1,500/visit, 6-12 visits/yr in the dry season if outsourced.
- Net meter / application / connectivity: Rs 1,500 connectivity fee plus meter and inspection costs (often Rs 12,000-20,000 in the installed quote for net-meter and labour).
- Batteries (optional, not part of net metering): Rs 20,000-35,000/kWh lithium; 8-15 year life. The app should not add a battery to the base case.

---

## 7. Degradation

### 7.1 First-year (LID/LeTID)

| Technology | First-year loss | Source |
|---|---|---|
| Mono PERC (p-type) | about 2.0-2.5% | All-India Survey; manufacturer datasheets |
| TOPCon (n-type) | about 1.0% (often <1%) | Datasheets / Technica summaries |
| HJT | about 0.8% | Datasheet summaries |
| Older poly/mono | 2-3% | All-India Survey |

PVsyst defaults to 2% LID for c-Si. PERC is known to suffer more LID; n-type avoids the boron-oxygen pathway.

### 7.2 Annual rate after year one

- **Warranty:** PERC <=0.55%/yr, TOPCon <=0.40%/yr, HJT about 0.25-0.38%/yr.
- **Field evidence:** All-India Survey average 0.8-0.9%/yr for c-Si; NREL PV Lifetime median 0.35-0.55%/yr; Jordan & Kurtz global median 0.5%/yr.
- **Hot-climate correction:** modules in hot climates showed roughly **3x** the median degradation of non-hot climates (Solar Energy 2024, 2,300+ samples).
- **Indian financial-model base case:** 1.0% first year then 0.40-0.55%/yr (Growthifye 2026). This is a model assumption, not a guarantee.
- **Gujarat-specific accelerators:** PID on humid/coastal strings, LeTID on older PERC in 65-75 C heat, encapsulant discolouration, solder fatigue.

**App recommendation:** d1 = 1.0% (TOPCon/HJT) or 2.0% (PERC), default 1.5% if unknown; d_annual = **0.6% base** for a hot-climate field estimate, with 0.45% optimistic and 0.9% conservative. Brochure 0.4% should be labelled "warranty", not "expected".

### 7.3 System-level vs module-level losses

Module degradation is only part of the long-term decline. System-level losses (inverter efficiency 96-98%, mismatch 2%, DC/AC wiring 2-3%, soiling, shading, availability 1-3%, IAM) are captured in PR. A PR of 0.75-0.80 is a realistic Gujarat design value; measured Gujarat rooftops range from 0.70 (Dediapada) to 0.88 (Anand, unusually high), and underperforming plants are far worse. PVWatts' default system losses are 14%.

---

## 8. Consumer behaviour and decision factors

### 8.1 What homeowners actually care about

Evidence from Indian surveys (CEEW national survey 2026, WRI five-city study, Ahmedabad perception study, post-installation survey):

- **Bill reduction is the number-one driver** (about 62% in the post-installation survey; the Ahmedabad study finds the same). Environment is secondary (44.8% cite it).
- **Payback period is the number-one deterrent** for non-adopters (28.6%), along with lack of net-metering knowledge (27%) and maintenance concerns.
- **Trust** matters more than price: lack of trusted installers and lack of clear information are top barriers. Peer/word-of-mouth adoption is a major driver.
- **Subsidy reduces a real barrier**, but disbursement delays and approval friction deter people.
- **Reliability expectation is often wrong:** many buyers expect power during outages; anti-islanding means a grid-tied inverter shuts off. This is a recurring post-installation disappointment.
- Awareness funnel (national): 57% aware -> 26% willing -> 5% initiated -> 1.4% installed. The gap is guidance and process, not demand.

### 8.2 Common failure modes of solar calculators

1. **Using the average bill rate for every kWh.** Solar avoids marginal slab energy, not the fixed charge, and exported surplus earns Rs 2.25, not Rs 7-9.
2. **Ignoring the export/ surplus rate.** Assuming full retail net metering for all generation overstates savings.
3. **Ignoring fixed charges that remain.** A "zero bill" is impossible while Rs 15-70/month fixed charges and duty on them remain.
4. **Ignoring inverter replacement and O&M.** A 25-year projection without a year-12 inverter swap flatters payback by about a year or more.
5. **Using brochure degradation (0.4%) instead of field degradation (0.6-0.9% in heat).**
6. **Ignoring seasonality.** A single annual PSH hides the July monsoon trough; monthly bills in Jul-Sep can look bad even when the annual number is fine.
7. **Generic 3.3 kW defaults.** The most-sold size is not necessarily the right size for a given bill, roof, sanctioned load or subsidy sweet spot.
8. **Ignoring self-consumption vs export timing** (less severe in Gujarat net metering than in export-only markets, but vital above 100% offset).
9. **Using nameplate capacity as production** (kW x 24 x 365-style errors).
10. **Optimistic tariff escalation** (5-8% compounding for 25 years) with no flat-rate sensitivity.
11. **Ignoring shade.** A shaded roof at PR 0.55-0.65 is common and calculators often assume an unshaded roof.
12. **Ignoring subsidy eligibility gates** (ALMM/DCR, registered vendor, deadline).

---

## 9. What makes a sizing recommendation trustworthy (industry evaluation criteria)

**To an installer:**
- Uses a location-specific POA irradiance at the actual tilt/azimuth (not horizontal GHI, not a national average).
- States PR and its components; matches PVsyst/PVWatts annual output within about 10% (PVWatts itself is documented as +/-10% annual).
- Respects shade-free area, row spacing, walkway and parapet clearances.
- Checks DC/AC ratio, string voltage window, inverter MPPT count and phase (1-phase vs 3-phase).
- Shows sanctioned load, fixed charge band and DISCOM feasibility.
- Uses ALMM/DCR modules from a PM Surya Ghar-registered vendor, and the exact model - not just the brand.
- Includes net metering application, meter and commissioning in the schedule.

**To a homeowner:**
- Starts from their actual bill and slab, not a national average.
- Separates "units you consume" from "units you export" and shows both values.
- Says plainly what the bill will still contain after solar.
- Shows payback as a range with conservative, base and optimistic cases, including inverter replacement.
- Is honest about monsoon months.
- Explains subsidy caps and marginal economics instead of "free electricity".
- Shows what happens if dust is not cleaned.
- Gives a written assumption list and cites the data source.
- Does not promise backup power without a battery.

---

## 10. Parameter table for the app

| Parameter | Typical range (Vadodara) | Why it matters | How the app should use it |
|---|---|---|---|
| Annual GHI / POA irradiation | GHI 2,026 kWh/m2/yr; POA 2,050-2,150 at 12-27 deg | Sets the energy ceiling | PSH = POA/365; document which plane |
| PSH | 5.55 horizontal; 5.6-5.7 at 12-15 deg; 5.9 at 27 deg | Core sizing input | `PSH_Vadodara = 5.7` default, 5.9 if tilt >= 20 deg, shown as an assumption |
| Performance ratio (PR) | 0.70-0.82; design 0.75-0.78 | Captures all system losses | `PR_calibrated = 0.76` base; 0.72 pessimistic, 0.80 optimistic |
| Module temp coefficient Pmax | -0.42%/C (old mono/poly) to -0.29 (TOPCon), -0.24 (HJT) | Heat loss | Loss = abs(TC) x (Tcell - 25); read from datasheet, do not assume |
| Cell temperature rise | +25 to +35 C at high irradiance | Drives heat loss | Tcell = Tamb + 30 C for worst case; +25 C typical |
| Soiling rate | 0.37 +/- 0.09%/day dry season | Largest controllable loss | Monthly soiling factor from cleaning interval; 3-5% annual with monthly cleaning |
| First-year degradation d1 | 0.8-2.5% | Permanent offset | 1.0% TOPCon/HJT, 2.0% PERC, 1.5% unknown |
| Annual degradation d_annual | 0.25-0.55% warranty; 0.5-0.9% field; ~1.2%+ hot-climate conservative | 25-yr total | 0.60% base, 0.45% optimistic, 0.90% conservative |
| Bifacial gain | 0-4% flush dark roof; 5-12% elevated white roof | Revenue (and a marketing claim to keep honest) | 0% default; +3% only if bifacial + albedo > 0.5 + elevated |
| Roof albedo | 0.2 concrete; 0.25-0.4 terracotta; 0.35-0.55 china mosaic; 0.6-0.8 white paint; 0.2-0.6 metal | Gates bifacial gain; cool-roof comfort | Use as categorical input, not a continuous number |
| Inverter efficiency | 96-98% | Yield | 0.97 inside PR |
| Inverter life / replacement | 10-15 yr; Rs 15,000-40,000 (3-5 kW) | Lifetime cost | Replace once at year 12 in cash flow |
| Module life / warranty | 25-30 yr; 80-87% at end | Horizon | 25-yr model is fine; show year-25 retention |
| Retail tariff - slab | Rs 3.05 / 3.50 / 4.15 / 5.20 | Savings | Telescopic slab calculation from the bill |
| FPPAS + duty | Rs 2.45/unit + 3.99% + 15% duty | Turns Rs 4.15 into about Rs 7.9 all-in | Include in every tariff computation; allow override |
| Marginal avoided rate | Rs 6.58 / 7.12 / 7.89 / 9.15 by slab | Value of a self-consumed unit | Price each unit at the marginal rate, not average |
| Fixed charge | Rs 15 / 25 / 45 / 70 by load | Not avoided by solar | Keep in post-solar bill |
| Surplus export rate | Rs 2.25/kWh (first 5 yr) | Penalty for oversizing | Value only `max(gen - consumption, 0)` |
| ToU concession | -Rs 0.60/unit 11:00-17:00 (smart meter) | Slightly lowers daytime credit | Optional sensitivity |
| Central subsidy | Rs 30k/kW to 2 kW + Rs 18k for 3rd kW, cap 78k | Capex | Compute by size; zero marginal beyond 3 kW |
| Gujarat state top-up | Only <=2.18 kWp; 10% of benchmark (5% SC/ST); ~Rs 33-34k at 2 kW | Changes optimal size | Show 2.18 kWp vs 3 kW net cost; flag 3-yr lock-in |
| Benchmark cost | Rs 50,000/kW first 2 kW; Rs 45,000/kW beyond | Reference for subsidy and quote sanity | Compare user quote to benchmark |
| Market installed cost | Rs 50,000-75,000/kW (1-3 kW); Rs 45,000-65,000/kW (5-10 kW) | Payback | Default Rs 60,000/kW for residential; allow override |
| Area per kWp | 6.5-7.5 m2/kWp incl. tilt row spacing | Roof check | 7.0 default; derive from module Wp/m2 and tilt if known |
| Sanctioned load | 1-10 kW residential | Fixed charge, phase, feasibility | Display alongside; not a hard kWp cap |
| Monthly consumption | From bill/OCR | Offset target | Use 12-month total; if only one month, annualise with a seasonal warning |
| Cleaning cost | Rs 500-1,500/visit | O&M | Optional 2-6 visits/yr |
| O&M / AMC | Rs 3,000-8,000/yr from year 6 | Payback | Include in 25-yr cash flow |
| Tariff escalation | 0-4% (claims of 5-8% are aggressive) | 25-yr NPV | 3% base; always show 0% flat case |
| Discount rate (optional) | 6-8% | NPV | Use for NPV/IRR if presenting ROI |
| Grid outage behaviour | Anti-islanding shuts inverter off | Consumer expectation | Explicit "no backup without battery" note |

---

## 11. Concrete implications for the app's models

### 11.1 Sizing

- Keep the two formulas, but make the inputs explicit and sourced:
  - `S_demand = Annual kWh x Target Offset / (365 x PSH x PR)` with PSH = 5.7 (12-15 deg tilt) and PR = 0.76.
  - Worked check with the field record: 4,551 kWh/yr x 100% / (365 x 5.7 x 0.76) = **2.88 kWp**, which is close to the existing 3.3 kWp system - a good sanity check.
  - `S_roof = Shadow-free area / 7.0` (sensitivity 6.5-7.5).
- Add a third number: `S_subsidy_optimum` = 2.18 kWp (if state top-up applies and the lock-in is acceptable) or 3 kW (central cap). Show all four: demand, roof, sanctioned load, subsidy optimum.
- Default **Target Offset to 80-90%**, not 100%. Reason: monthly surplus is worth Rs 2.25 against Rs 6.6-9.2 avoided. A monthly netting model should show the user how much of their generation becomes Rs 2.25 surplus at each offset level.
- Area per kWp should be derived when module data is known: `m2/kWp = module area / (module Wp/1000) x row-spacing factor (1.25-1.4 at 12-15 deg) x walkway factor (1.1)`.

### 11.2 The "above 3 kW still saves money" explanation

The current claim is only conditionally true. Make it conditional in the UI:

- Marginal cost above 3 kW: about Rs 50,000-60,000/kW (no subsidy).
- Marginal generation: about 1,580 kWh/kW/yr.
- If **self-consumed** at Rs 7.5-9.15/unit: about Rs 12,000-14,500/yr -> payback 4-5 years. True: it saves money.
- If **exported** at Rs 2.25: about Rs 3,550/yr -> payback 14-17 years. Still positive over 25 years, but weak.
- So the correct statement is: "Above 3 kW you lose the subsidy, but each extra kW still pays back in about 4-5 years if your home uses the units; it pays back slowly if you export them. Check your offset."

Also explain the subsidy cliff: 2.18 kWp with state top-up can cost less net than 3 kW with central subsidy only.

### 11.3 Degradation

- Keep the project's formula: `E1 = S x PSH x 365 x PR x (1 - d1)`, `Ey = E1 x (1 - d)^(y-1)`.
- Defaults: `d1 = 1.5%`, `d = 0.60%`; expose 0.45% and 0.90% as sensitivity.
- 25-year total = `E1 x (1 - (1-d)^25) / d`.
- Year-25 retention examples: d1 1.5% + d 0.6% -> 85.4%; d 0.9% -> 78.5%; d 0.45% -> 88.5%.
- Add a separate line for **inverter downtime/availability** (1-2%) and **one inverter replacement** at year 12; do not bury them in d.
- If PR already includes soiling, do not subtract soiling again in d.

### 11.4 Financial model

Replace a flat "export rate" with monthly netting:

```
for each month m:
    gen_m  = S_final x PSH_m x days_m x PR x degradation_factor(m)
    cons_m = consumption_m
    value_m = min(gen_m, cons_m) x retail_m + max(gen_m - cons_m, 0) x 2.25
```

where `retail_m` is the slab-wise marginal tariff including FPPAS and duty. If only annual consumption is known, use the annual average per month and show a warning that the surplus estimate is uncertain.

Then:

- Capex = `S_final x cost_per_kW - subsidy(S_final)`.
- Cash flow = `value_m - O&M - cleaning - inverter_replacement(year 12)`; fixed charges are unchanged.
- Show **payback range** (conservative/base/optimistic), not one number, and a 25-year NPV at 6-8%.
- Escalate the retail tariff at 3% base (0% case always shown); keep the export rate flat at Rs 2.25 for the first 5 years and note the post-5-year uncertainty.
- Add a "drag" of 3-6 months before commissioning for application/meter/monsoon.

Worked example (3 kW, 1,580 kWh/kW/yr, full self-consumption at Rs 7.5): about Rs 35,500/yr against Rs 1.02 lakh net cost after Rs 78,000 subsidy -> about 2.9 years + inverter. At 40% surplus exported at Rs 2.25: about Rs 25,400/yr -> about 4.0 years + inverter. That gap is exactly what the app should make visible.

### 11.5 Trust and presentation

- Label each assumption with its source and date.
- Show a "what could go wrong" panel: monsoon, dust, inverter failure, export rate, subsidy delay, hot-climate degradation.
- Distinguish **net metering** (retail offset within the month) from **export** (Rs 2.25) in plain language.
- State clearly: no backup during outages without a battery.

---

## 12. Open risks and uncertainties

| # | Risk | Why it matters | Suggested mitigation |
|---|---|---|---|
| 1 | Irradiance source disagreement (IMD vs NASA vs Solargis) | 5-10% yield swing | Pick one source, cite it, show sensitivity |
| 2 | DNI/DHI split not retrieved for Vadodara | Affects diffuse-heavy season assumptions | Pull Global Solar Atlas DIF/DNI layers |
| 3 | PSH value depends on tilt | 12.8 deg vs 27 deg differs by a few % | Use tilt-specific PSH or an explicit tilt derate |
| 4 | FPPAS revised quarterly; duty can change | Rs 7.5 vs Rs 8.3 all-in | Make tariff a user-editable input and stamp the date |
| 5 | Gujarat state top-up is new (Oct 2026) and secondary sources disagree on amounts | Could change optimal size recommendation | Treat as "reported", verify with MGVCL/GUVNL notification |
| 6 | GERC 2026 DRES Regulations implemented 30 Oct 2026 | Net-metering capacity, surplus treatment and process details may settle differently | Verify with MGVCL before final submission |
| 7 | Export rate after 5 years is a formula, not a number | Long-term cash flow uncertainty | Show flat Rs 2.25 and a lower sensitivity |
| 8 | PM Surya Ghar ends 31 March 2027 | Subsidy may vanish for later users | Show a no-subsidy case; note the deadline |
| 9 | Degradation spread in hot climates is huge (0.5-1.5%/yr) | 25-yr total varies by 10-15% | Use three degradation scenarios |
| 10 | Bifacial gain is installation-dependent | Marketing numbers (up to 30%) are not rooftop numbers | Cap at 8%, default 0% |
| 11 | 6.5-7.5 m2/kWp is a design assumption | Roof fit could be wrong by 15% | Derive from module dimensions when available |
| 12 | OCR bill errors (units, sanctioned load, phase) | Garbage in, garbage out | Show parsed fields for user confirmation; never silently trust |
| 13 | Example record's panel surface temperature 36.4 C at 708 W/m2 is low | Suggests a reading taken at a cool moment or shaded sensor | Flag, and don't calibrate PR on a single snapshot |
| 14 | Shading and roof condition are site-specific | 10-30% loss easily | Require a shade estimate input |
| 15 | Single-month consumption annualised | Seasonal error | Require 12 months of bill history when possible |
| 16 | Industrial dust near GIDC areas | Faster soiling | Let user choose a soiling regime |

---

## 13. Research sources

**Solar resource and climate**
- IMD Baroda climatological table, reproduced in CGWB Vadodara district report (cgwb.gov.in) - monthly temperature, humidity, sunshine, solar radiation, rainfall.
- Solarific / PVGIS - Vadodara tilt and generation (5.9 PSH, 27 deg optimum, July/March ratio).
- Global Solar Atlas (World Bank/ESMAP/Solargis), via Qbits state table - Gujarat GHI 2,010 kWh/m2, 6.01 PSH, 26 deg optimum, 1,701 kWh/kWp.
- Sunfit Solar Vadodara - 5.4 kWh/m2/day (NASA POWER), 4.2 units/kW/day at 77%.
- WeatherBlaze Vadodara climate summary (NASA POWER 1981-2025).
- Vikram Solar case study, Voith Hydro Vadodara - 1,595 kWh/kWp/yr.

**Soiling, degradation, heat**
- Valerino et al., Solar Energy 2020 (IIT Gandhinagar) - 0.37%/day Gujarat.
- Taypro and Heaven Designs field summaries - cleaning economics.
- All-India Survey of PV Module Reliability 2018 (NCPRE IIT Bombay / MNRE) - 0.8-0.9%/yr, LID 2-3%.
- Solar Energy 2024 longitudinal study (2,300+ modules) - hot-climate degradation about 3x.
- NREL PV Lifetime Project 2024; Jordan & Kurtz (NREL).
- Blues Renewables / Ingro / Growthifye 2026 technology summaries - TOPCon vs PERC temperature coefficients, warranty vs field.

**Albedo and bifacial**
- LBNL Heat Island Group and cool-roof review tables - material reflectance.
- Studio Matrx Cool Roof Guide India; Qbits bifacial module glossary; Sun Wave and R-Solar India bifacial guides; IEA PVPS Task 13 bifacial report; Energy Conversion & Management 2024 rooftop bifacial study.

**Policy, tariff, net metering, subsidy**
- GERC Tariff Order for MGVCL FY 2026-27, 25 March 2026 (gercin.org).
- MGVCL tariff summaries via ElectricBillTool, CalcNetra, TheDiscomBill, SmartCalc (all consistent with the order).
- GERC (Grid Interactive DRES) Regulations 2026, Notification 11 of 2026 (30 Oct 2026), gazette text.
- QuickEstimate MGVCL net metering guide; Heaven Green Energy Gujarat solar rules; Get Solar India net metering table.
- PM Surya Ghar portal (pmsuryaghar.gov.in); MNRE Order 318/17/2024; Gujarat state top-up reports (Solnce Energy, Smartblogs, Bhanu PV Solar, Bajaj Finserv).

**Costs and equipment**
- Pitchsun, Solnce, Spectra Solar, VORAVUE Dec 2026 tracker, Intersolar Systems, KLK India, Earth Energy Log - installed cost ranges and MNRE benchmark.
- Blues Renewables, Myr Solar, Credence Solar, Atal Solar - Indian module brands and technologies.
- Heaven Green Energy, Qbits, Kondaas, Balcony Solar - inverter life, replacement cost, warranty.

**Consumer behaviour**
- CEEW 2026 national survey "What Drives Rooftop Solar Installation Decisions in Indian Homes?"
- WRI 2018 five-city study; CEEW East Delhi 2019.
- Ahmedabad perception study (ScienceDirect 2025); post-installation survey (ISES Solar World Congress 2025).
- SurgePV, MySolarROI, AxiaEstimate, CalcOver, EpiSensor - calculator pitfalls.

---

*Report ends. All figures should be re-verified against primary sources before the final project submission, especially tariff, subsidy and net-metering numbers.*
