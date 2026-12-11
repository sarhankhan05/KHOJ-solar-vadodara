"""Load-shifting planner: when to run each appliance, and what it is worth (F42-F52).

``core/load_shift.py`` (F19-F24) puts one rupee figure on shifting using monthly
totals. That figure cannot be right for every billing rule, because the value
of running an appliance at midday depends on *how the meter settles*:

* **Gujarat billing-cycle net metering (today).** Exports are set off against
  imports unit for unit across the whole billing month, whatever the hour.
  Moving a load to midday leaves the month's net units, and so the energy bill,
  unchanged. Shifting is worth money only through the smart-meter ToU
  concession on imports, and it *costs* money when moving a load wastes
  energy (a geyser tank loses heat, pre-cooled air warms up).
* **Net billing (if the rules move that way).** Imports are billed, exports
  are credited at the export rate, hour by hour. Every unit used from your own
  panels instead of exported saves ``import rate - export rate``.

This planner works hour by hour and reports both, so a household is never told
a net-metering saving that the meter will not pay.

Formulas (``docs/FORMULAS.md``)
-------------------------------
F42 Daily energy per appliance      ``uses/week / 7 x season_m x kWh per use``
F43 Share that can move             ``phi = willingness x availability``
F44 Rest-of-house demand            ``daily demand - appliance energy``, spread
                                    by the home shape (F41)
F45 Spare solar                     ``R_t = max(solar_t - demand_t, 0)``
F46 Best start                      the start inside the allowed window that
                                    maximises ``sum_t min(run_t, R_t)``
F47 Self-consumption / sufficiency  ``sum min(S, D) / sum S`` and ``/ sum D``
F48 Value under net billing         ``bill(imports, exports) before - after``
F49 Value under net metering        ``net bill before - after + ToU change``
F50 Extra energy from moving        ``kWh moved x loss factor``
F51 Evening grid use / battery hint ``sum import (17:00-23:00)``
F52 Willingness sweep               the same plan at 0, 25, 50, 75, 100 %

Everything is a typical-day model. It does not know the actual home, so every
number is labelled an estimate and the UI says so.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from .appliance_catalog import CATALOG, FlexAppliance, availability, get_flex
from .day_model import (
    MONTH_DAYS,
    MONTHS,
    SLOT_HOURS,
    SLOTS_PER_DAY,
    day_types,
    home_shape,
    hours_of,
    solar_noon_hour,
)
from .finance import net_metering_month
from .irradiance import monthly_energy_share
from .tariff import DEFAULT_TARIFF, TariffConfig, bill_breakdown

#: Never let the chosen appliances be more than this share of the household's use.
MAX_FLEX_SHARE = 0.75
#: Time-of-use window of the smart-meter concession (clock hours).
TOU_WINDOW = (11.0, 17.0)
EVENING_WINDOW = (17.0, 23.0)
_EPS = 1e-9


# --- inputs -------------------------------------------------------------------
@dataclass(frozen=True)
class ApplianceChoice:
    """One appliance the person has, with optional size and weekly uses."""

    key: str
    size: str | None = None
    uses_per_week: float | None = None

    def __post_init__(self) -> None:
        app = get_flex(self.key)
        app.variant(self.size)
        if self.uses_per_week is not None and not 0 <= self.uses_per_week <= 56:
            raise ValueError("uses_per_week must be between 0 and 56")


@dataclass(frozen=True)
class PlanInput:
    """What the planner needs about the household and its solar system."""

    monthly_kwh: float
    annual_generation_kwh: float
    choices: tuple[ApplianceChoice, ...]
    willingness: float = 0.5
    presence: str = "sometimes"
    automation: bool = False
    smart_meter: bool = False
    export_rate_inr: float = 2.25
    load_kw: float = 7.0
    tou_concession_inr: float = 0.60
    custom_shape: tuple[float, ...] | None = None
    tariff: TariffConfig = DEFAULT_TARIFF

    def __post_init__(self) -> None:
        if self.monthly_kwh <= 0:
            raise ValueError("monthly_kwh must be > 0")
        if self.annual_generation_kwh < 0:
            raise ValueError("annual_generation_kwh must be >= 0")
        if not 0 <= self.willingness <= 1:
            raise ValueError("willingness must be in [0, 1]")
        if self.export_rate_inr < 0 or self.tou_concession_inr < 0:
            raise ValueError("rates must be >= 0")
        keys = [c.key for c in self.choices]
        if len(set(keys)) != len(keys):
            raise ValueError("each appliance can be listed only once")


# --- small helpers ------------------------------------------------------------
def clock(hour: float) -> str:
    """``11.5 -> '11:30 AM'``."""
    minutes = int(round(hour * 60)) % (24 * 60)
    h, m = divmod(minutes, 60)
    suffix = "AM" if h < 12 else "PM"
    return f"{h % 12 or 12}:{m:02d} {suffix}"


def _profile(start_h: float, power_kw: float, hours: float) -> dict[int, float]:
    """kWh per half-hour slot for a run, wrapping past midnight."""
    out: dict[int, float] = {}
    end = start_h + hours
    k = int(math.floor(start_h / SLOT_HOURS + _EPS))
    while k * SLOT_HOURS < end - _EPS:
        overlap = min(end, (k + 1) * SLOT_HOURS) - max(start_h, k * SLOT_HOURS)
        if overlap > _EPS:
            slot = k % SLOTS_PER_DAY
            out[slot] = out.get(slot, 0.0) + power_kw * overlap
        k += 1
    return out


def _add(target: list[float], prof: dict[int, float], scale: float = 1.0) -> None:
    for slot, kwh in prof.items():
        target[slot] += kwh * scale


def _coverage(prof: dict[int, float], spare: list[float]) -> float:
    return sum(min(kwh, spare[slot]) for slot, kwh in prof.items())


def _weighted_median(values: list[tuple[float, float]]) -> float:
    ordered = sorted(values)
    total = sum(w for _, w in ordered)
    if total <= 0:
        return ordered[len(ordered) // 2][0]
    acc = 0.0
    for v, w in ordered:
        acc += w
        if acc >= total / 2.0:
            return v
    return ordered[-1][0]


# --- prepared appliance -------------------------------------------------------
@dataclass
class _Prepared:
    spec: FlexAppliance
    size: str
    kwh_use: float
    run_h: float
    power_kw: float
    uses_week: float
    avail: float
    phi: float
    loss: float
    #: kWh per day in each month, before any scaling
    daily_kwh: list[float] = field(default_factory=list)


def _prepare(inp: PlanInput) -> list[_Prepared]:
    prepared: list[_Prepared] = []
    for c in inp.choices:
        spec = get_flex(c.key)
        variant = spec.variant(c.size)
        uses_week = spec.default_uses_per_week if c.uses_per_week is None else c.uses_per_week
        avail = availability(spec, inp.presence, inp.automation)
        daily = [uses_week / 7.0 * spec.season[m] * variant.kwh_per_use for m in range(12)]  # F42
        prepared.append(
            _Prepared(
                spec=spec,
                size=variant.key,
                kwh_use=variant.kwh_per_use,
                run_h=variant.run_hours,
                power_kw=variant.power_kw,
                uses_week=uses_week,
                avail=avail,
                phi=inp.willingness * avail,  # F43
                loss=spec.loss_factor,
                daily_kwh=daily,
            )
        )
    # Biggest annual energy first, so a heater is not squeezed out by a washing machine.
    prepared.sort(key=lambda p: sum(p.daily_kwh[m] * MONTH_DAYS[MONTHS[m]] for m in range(12)), reverse=True)
    return prepared


# --- the year, one appliance at a time -----------------------------------------
STRETCH_STEPS = (1.0, 1.25, 1.5, 2.0)


def _stretches(spec: FlexAppliance) -> list[float]:
    return [x for x in STRETCH_STEPS if x <= spec.max_stretch + _EPS]


def _candidates(spec: FlexAppliance, dur: float) -> list[int]:
    first = int(math.ceil(spec.window[0] / SLOT_HOURS - _EPS))
    last = int(math.floor((spec.window[1] - dur) / SLOT_HOURS + _EPS))
    return list(range(first, last + 1))


def _import_export(d: list[float], s: list[float]) -> tuple[float, float]:
    imp = sum(max(a - b, 0.0) for a, b in zip(d, s))
    exp = sum(max(b - a, 0.0) for a, b in zip(d, s))
    return imp, exp


def _window_import(d: list[float], s: list[float], window: tuple[float, float]) -> float:
    lo, hi = int(window[0] / SLOT_HOURS), int(window[1] / SLOT_HOURS)
    return sum(max(d[k] - s[k], 0.0) for k in range(lo, hi))


@dataclass
class _State:
    """One kind of day (clear or cloudy) in one month."""

    month: int
    kind: str
    weight: float  # share of the month's days
    days: int
    solar: list[float]
    scale: float  # < 1 if the chosen appliances had to be scaled down
    d0: list[float] = field(default_factory=list)
    d1: list[float] = field(default_factory=list)
    placed: list[float] = field(default_factory=list)
    habitual: dict[str, dict[int, float]] = field(default_factory=dict)
    steps: list[tuple[float, float]] = field(default_factory=list)
    loss_steps: list[float] = field(default_factory=list)
    tou_steps: list[float] = field(default_factory=list)
    apps: dict[str, dict[str, Any]] = field(default_factory=dict)
    spare0: list[float] = field(default_factory=list)

    @property
    def w(self) -> float:
        """Weight of this day type in a whole year (days)."""
        return self.weight * self.days


def _build_states(inp: PlanInput, apps: list[_Prepared]) -> list[_State]:
    states: list[_State] = []
    for m in range(12):
        gen_day, demand_day = _month_inputs(inp, m)
        shape = home_shape(m, inp.presence, inp.custom_shape)
        flex = [p.daily_kwh[m] for p in apps]
        cap = demand_day * MAX_FLEX_SHARE
        scale = min(1.0, cap / sum(flex)) if sum(flex) > _EPS else 1.0  # F44
        other = demand_day - sum(flex) * scale
        for kind, weight, solar in day_types(m, gen_day):
            st = _State(m, kind, weight, MONTH_DAYS[MONTHS[m]], list(solar), scale)
            st.d0 = [other * x for x in shape]
            for p, e in zip(apps, flex):
                prof: dict[int, float] = {}
                for start, w in p.spec.habitual_starts:
                    for slot, kwh in _profile(start, e * scale * w / p.run_h, p.run_h).items():
                        prof[slot] = prof.get(slot, 0.0) + kwh
                st.habitual[p.spec.key] = prof
                _add(st.d0, prof)
            st.d1 = st.d0[:]
            st.placed = [0.0] * SLOTS_PER_DAY
            st.spare0 = [max(s - d, 0.0) for s, d in zip(st.solar, st.d0)]
            st.steps = [_import_export(st.d1, st.solar)]
            st.loss_steps = [0.0]
            st.tou_steps = [_window_import(st.d1, st.solar, TOU_WINDOW)]
            states.append(st)
    return states


def _plan_year(inp: PlanInput, apps: list[_Prepared], states: list[_State]) -> dict[str, dict[str, Any]]:
    """Place every appliance, one at a time, with one start time for the whole year.

    For each appliance the planner scores every allowed start (and, for an EV
    charger, every lower charging power) by how much of the run the spare solar
    covers across the *whole year* (clear and cloudy days, weighted by how many
    days of each there are). It also records the best start for each month on
    its own, which is what the seasonal tips are built from.
    """
    noon_year = sum(solar_noon_hour(m) for m in range(12)) / 12.0
    decisions: dict[str, dict[str, Any]] = {}
    for p in apps:
        key = p.spec.key
        base_dur = p.run_h * (1.0 + p.loss)
        energy_run = p.kwh_use * (1.0 + p.loss)
        options = [(x, base_dur * x) for x in _stretches(p.spec) if _candidates(p.spec, base_dur * x)]
        for st in states:
            st.apps[key] = {"moved_kwh": 0.0, "run_kwh": 0.0, "covered_kwh": 0.0, "loss_kwh": 0.0}
        uses = [p.uses_week / 7.0 * p.spec.season[st.month] * st.scale for st in states]
        runs = [u * p.phi if options else 0.0 for u in uses]
        decision: dict[str, Any] = {"start": None, "stretch": 1.0, "tuned": {}}
        active = [(st, r) for st, r in zip(states, runs) if r > _EPS and sum(st.habitual[key].values()) > _EPS]
        if active:
            # 1. take the moved share of its habitual use out of the day
            for st, r in active:
                share = min(r * p.kwh_use / sum(st.habitual[key].values()), 1.0)
                _add(st.d1, st.habitual[key], -share)
            # 2. score every (stretch, start) over the whole year
            table: dict[tuple[float, int], list[float]] = {}  # -> [covered, overlap, weight]
            by_month: dict[int, dict[tuple[float, int], float]] = {m: {} for m in range(12)}
            for stretch, dur in options:
                power = energy_run / dur
                for slot in _candidates(p.spec, dur):
                    prof = _profile(slot * SLOT_HOURS, power, dur)
                    cov = ovl = wsum = 0.0
                    for st, r in active:
                        wgt = st.w * min(r, 1.0)
                        spare = [max(s - d, 0.0) for s, d in zip(st.solar, st.d1)]
                        c = _coverage(prof, spare)
                        cov += wgt * c
                        ovl += wgt * sum(min(kwh, st.placed[sl]) for sl, kwh in prof.items())
                        wsum += wgt
                        mm = by_month[st.month]
                        mm[(stretch, slot)] = mm.get((stretch, slot), 0.0) + st.weight * min(r, 1.0) * c
                    table[(stretch, slot)] = [cov, ovl, wsum]
            top = max(v[0] for v in table.values())
            tol = max(1e-7, 0.02 * energy_run * max(v[2] for v in table.values()))
            tied = [(k, v) for k, v in table.items() if v[0] >= top - tol]

            def rank(item: tuple[tuple[float, int], list[float]]) -> tuple[float, int, float, float]:
                (stretch, slot), (_, ovl, _) = item
                mid = slot * SLOT_HOURS + base_dur * stretch / 2.0
                return (stretch, int(abs(mid - noon_year)), round(ovl, 3), abs(mid - noon_year))

            (h_stretch, h_slot), _ = min(tied, key=rank)
            decision.update(start=h_slot * SLOT_HOURS, stretch=h_stretch)
            for m in range(12):
                if by_month[m]:
                    best_key = max(by_month[m], key=lambda k: (round(by_month[m][k], 6), -abs(k[1] * SLOT_HOURS - noon_year)))
                    decision["tuned"][m] = (best_key[1] * SLOT_HOURS, best_key[0], by_month[m][best_key])
            # 3. place it in every kind of day
            dur = base_dur * h_stretch
            prof_main = _profile(h_slot * SLOT_HOURS, energy_run / dur, dur)
            for st, r in active:
                rec = st.apps[key]
                rounds = int(math.ceil(r - _EPS))
                for k in range(rounds):
                    w = min(1.0, r - k)
                    spare = [max(s - d, 0.0) for s, d in zip(st.solar, st.d1)]
                    if k == 0:
                        prof = prof_main
                    else:  # a second run on the same day: take the best remaining slot
                        c0 = _candidates(p.spec, base_dur)
                        best = max(c0, key=lambda sl: _coverage(_profile(sl * SLOT_HOURS, energy_run / base_dur, base_dur), spare))
                        prof = _profile(best * SLOT_HOURS, energy_run / base_dur, base_dur)
                    rec["covered_kwh"] += w * _coverage(prof, spare)
                    rec["run_kwh"] += w * sum(prof.values())
                    rec["loss_kwh"] += w * (sum(prof.values()) - p.kwh_use)
                    _add(st.d1, prof, w)
                    _add(st.placed, prof, w)
                rec["moved_kwh"] = r * p.kwh_use
        decisions[key] = decision
        for st in states:
            st.steps.append(_import_export(st.d1, st.solar))
            st.loss_steps.append(st.loss_steps[-1] + st.apps[key]["loss_kwh"])
            st.tou_steps.append(_window_import(st.d1, st.solar, TOU_WINDOW))
    return decisions


def _month_inputs(inp: PlanInput, m: int) -> tuple[float, float]:
    """``(daily generation, daily demand)`` for month index ``m``."""
    days = MONTH_DAYS[MONTHS[m]]
    gen_day = inp.annual_generation_kwh * monthly_energy_share()[MONTHS[m]] / days
    return gen_day, inp.monthly_kwh / days


def _fold(values: list[float]) -> list[float]:
    return hours_of(values)


def _cost_net_billing(imports: float, exports: float, inp: PlanInput) -> float:
    """F48: a month's bill under net billing (imports billed, exports credited)."""
    return bill_breakdown(imports, inp.load_kw, inp.tariff).total_inr - exports * inp.export_rate_inr


def _cost_net_metering(consumption: float, generation: float, inp: PlanInput) -> float:
    """F49: a month's net cost under billing-cycle net metering (F12)."""
    r = net_metering_month("m", consumption, generation, inp.load_kw, inp.export_rate_inr, inp.tariff)
    return r.bill_after_inr - r.export_income_inr


def run_plan(inp: PlanInput) -> dict[str, Any]:
    """The full plan for one household, as JSON-ready data."""
    apps = _prepare(inp)
    states = _build_states(inp, apps)
    decisions = _plan_year(inp, apps, states)
    shares = monthly_energy_share()
    by_month: list[list[_State]] = [[st for st in states if st.month == m] for m in range(12)]

    n_steps = len(apps) + 1
    value_b = [0.0] * len(apps)
    value_a = [0.0] * len(apps)
    months_out: list[dict[str, Any]] = []
    typical: list[dict[str, Any]] = []
    heat: list[list[float]] = []
    annual = {k: 0.0 for k in (
        "solar", "demand0", "demand1", "used0", "used1", "imp0", "imp1", "exp0", "exp1",
        "eve0", "eve1", "tou0", "tou1", "loss",
    )}
    app_year = {
        p.spec.key: {"moved": 0.0, "run": 0.0, "covered": 0.0, "loss": 0.0,
                     "cov_m": [None] * 12, "moved_m": [0.0] * 12}
        for p in apps
    }
    eve = (int(EVENING_WINDOW[0] / SLOT_HOURS), int(EVENING_WINDOW[1] / SLOT_HOURS))

    def avg(row: list[_State], f) -> float:
        return sum(st.weight * f(st) for st in row)

    def avg_slots(row: list[_State], f) -> list[float]:
        return [sum(st.weight * f(st, k) for st in row) for k in range(SLOTS_PER_DAY)]

    for m in range(12):
        key, days, row = MONTHS[m], MONTH_DAYS[MONTHS[m]], by_month[m]
        solar = avg_slots(row, lambda st, k: st.solar[k])
        d0 = avg_slots(row, lambda st, k: st.d0[k])
        d1 = avg_slots(row, lambda st, k: st.d1[k])
        spare0 = avg_slots(row, lambda st, k: st.spare0[k])
        imp0, exp0 = avg(row, lambda st: st.steps[0][0]), avg(row, lambda st: st.steps[0][1])
        imp1, exp1 = avg(row, lambda st: st.steps[-1][0]), avg(row, lambda st: st.steps[-1][1])
        used0 = avg(row, lambda st: sum(min(s, d) for s, d in zip(st.solar, st.d0)))
        used1 = avg(row, lambda st: sum(min(s, d) for s, d in zip(st.solar, st.d1)))
        tou0, tou1 = avg(row, lambda st: st.tou_steps[0]), avg(row, lambda st: st.tou_steps[-1])
        loss = avg(row, lambda st: st.loss_steps[-1])
        eve0 = avg(row, lambda st: sum(max(st.d0[k] - st.solar[k], 0.0) for k in range(*eve)))
        eve1 = avg(row, lambda st: sum(max(st.d1[k] - st.solar[k], 0.0) for k in range(*eve)))
        s_tot, dem0, dem1 = sum(solar), sum(d0), sum(d1)
        months_out.append({
            "month": key, "days": days,
            "solar_kwh_day": s_tot, "demand_kwh_day": dem0,
            "self_consumption_before_pct": 100 * used0 / s_tot if s_tot > _EPS else None,
            "self_consumption_after_pct": 100 * used1 / s_tot if s_tot > _EPS else None,
            "self_sufficiency_before_pct": 100 * used0 / dem0 if dem0 > _EPS else None,
            "self_sufficiency_after_pct": 100 * used1 / dem1 if dem1 > _EPS else None,
            "import_before_kwh_day": imp0, "import_after_kwh_day": imp1,
            "export_before_kwh_day": exp0, "export_after_kwh_day": exp1,
            "evening_import_before_kwh_day": eve0, "evening_import_after_kwh_day": eve1,
            "clear_day_share": row[0].weight,
            "generation_kwh_month": inp.annual_generation_kwh * shares[key],
            "consumption_kwh_month": inp.monthly_kwh,
        })
        typical.append({
            "month": key,
            "solar": _fold(solar), "demand_before": _fold(d0), "demand_after": _fold(d1),
            "import_before": _fold(avg_slots(row, lambda st, k: max(st.d0[k] - st.solar[k], 0.0))),
            "import_after": _fold(avg_slots(row, lambda st, k: max(st.d1[k] - st.solar[k], 0.0))),
            "export_before": _fold(avg_slots(row, lambda st, k: max(st.solar[k] - st.d0[k], 0.0))),
            "export_after": _fold(avg_slots(row, lambda st, k: max(st.solar[k] - st.d1[k], 0.0))),
        })
        heat.append(_fold(spare0))
        for name, val in (("solar", s_tot), ("demand0", dem0), ("demand1", dem1), ("used0", used0), ("used1", used1),
                          ("imp0", imp0), ("imp1", imp1), ("exp0", exp0), ("exp1", exp1), ("eve0", eve0), ("eve1", eve1),
                          ("tou0", tou0), ("tou1", tou1), ("loss", loss)):
            annual[name] += val * days

        # money, one month at a time, step by step so each appliance gets its own share (F48/F49)
        gen_month = inp.annual_generation_kwh * shares[key]
        prev_b = _cost_net_billing(imp0 * days, exp0 * days, inp)
        prev_a = _cost_net_metering(inp.monthly_kwh, gen_month, inp)
        prev_tou = tou0 * days
        for i in range(1, n_steps):
            ii = avg(row, lambda st: st.steps[i][0]) * days
            ee = avg(row, lambda st: st.steps[i][1]) * days
            ll = avg(row, lambda st: st.loss_steps[i]) * days
            tt = avg(row, lambda st: st.tou_steps[i]) * days
            cost_b = _cost_net_billing(ii, ee, inp)
            cost_a = _cost_net_metering(inp.monthly_kwh + ll, gen_month, inp)
            value_b[i - 1] += prev_b - cost_b
            tou_gain = inp.tou_concession_inr * (tt - prev_tou) if inp.smart_meter else 0.0
            value_a[i - 1] += prev_a - cost_a + tou_gain
            prev_b, prev_a, prev_tou = cost_b, cost_a, tt

        for p in apps:
            k = p.spec.key
            ay = app_year[k]
            run = avg(row, lambda st: st.apps[k]["run_kwh"])
            cov = avg(row, lambda st: st.apps[k]["covered_kwh"])
            mv = avg(row, lambda st: st.apps[k]["moved_kwh"])
            ls = avg(row, lambda st: st.apps[k]["loss_kwh"])
            ay["moved"] += mv * days
            ay["run"] += run * days
            ay["covered"] += cov * days
            ay["loss"] += ls * days
            ay["cov_m"][m] = 100 * cov / run if run > _EPS else None
            ay["moved_m"][m] = mv

    appliances: list[dict[str, Any]] = []
    for i, p in enumerate(apps):
        k = p.spec.key
        ay = app_year[k]
        dec = decisions[k]
        start, stretch = dec["start"], dec["stretch"]
        dur = p.run_h * (1.0 + p.loss) * stretch
        hab_hours = [0.0] * 24
        for s0, w in p.spec.habitual_starts:
            for slot, kwh in _profile(s0, 1.0 / p.run_h, p.run_h).items():
                hab_hours[slot // 2] += w * kwh
        tuned_start = [dec["tuned"][m][0] if m in dec["tuned"] else None for m in range(12)]
        tuned_cov = []
        for m in range(12):
            run = sum(st.weight * st.apps[k]["run_kwh"] for st in by_month[m])
            tuned_cov.append(100 * dec["tuned"][m][2] / run if (m in dec["tuned"] and run > _EPS) else None)
        appliances.append({
            "key": k, "label": p.spec.label, "kind": p.spec.kind, "size": p.size,
            "size_label": p.spec.variant(p.size).label,
            "kwh_per_use": p.kwh_use, "run_hours": p.run_h, "power_kw": p.power_kw,
            "uses_per_week": p.uses_week, "availability": p.avail,
            "share_moved": p.phi, "loss_factor": p.loss, "needs": p.spec.needs, "hassle": p.spec.hassle,
            "window": list(p.spec.window),
            "start_hour": start, "end_hour": (start + dur) if start is not None else None,
            "duration_hours": dur, "stretch": stretch,
            "run_power_kw": p.kwh_use * (1.0 + p.loss) / dur if dur else p.power_kw,
            "habitual_hours": hab_hours,
            "coverage_pct": 100 * ay["covered"] / ay["run"] if ay["run"] > _EPS else None,
            "coverage_pct_by_month": ay["cov_m"],
            "tuned_start_by_month": tuned_start,
            "tuned_coverage_pct_by_month": tuned_cov,
            "moved_kwh_day_by_month": ay["moved_m"],
            "moved_kwh_year": ay["moved"], "solar_kwh_year": ay["covered"], "extra_kwh_year": ay["loss"],
            "value_net_billing_inr": value_b[i], "value_net_metering_inr": value_a[i],
            "tip": p.spec.tip, "caution": p.spec.caution,
        })

    s_tot = annual["solar"]
    eve_after = annual["eve1"] / 365.0
    exp_after = annual["exp1"] / 365.0
    summary = {
        "self_consumption_before_pct": 100 * annual["used0"] / s_tot if s_tot > _EPS else None,
        "self_consumption_after_pct": 100 * annual["used1"] / s_tot if s_tot > _EPS else None,
        "self_sufficiency_before_pct": 100 * annual["used0"] / annual["demand0"] if annual["demand0"] > _EPS else None,
        "self_sufficiency_after_pct": 100 * annual["used1"] / annual["demand1"] if annual["demand1"] > _EPS else None,
        "import_before_kwh_year": annual["imp0"], "import_after_kwh_year": annual["imp1"],
        "export_before_kwh_year": annual["exp0"], "export_after_kwh_year": annual["exp1"],
        "moved_kwh_year": sum(a["moved_kwh_year"] for a in appliances),
        "moved_kwh_day": sum(a["moved_kwh_year"] for a in appliances) / 365.0,
        "solar_kwh_year": sum(a["solar_kwh_year"] for a in appliances),
        "extra_kwh_year": annual["loss"],
        "evening_import_before_kwh_day": annual["eve0"] / 365.0,
        "evening_import_after_kwh_day": eve_after,
        "battery_hint_kwh": round(min(eve_after, exp_after) * 2) / 2.0 if exp_after > 0 else 0.0,
        "value_net_billing_inr": sum(value_b),
        "value_net_metering_inr": sum(value_a),
        "tou_window_import_change_kwh_year": annual["tou1"] - annual["tou0"],
        "flex_scaled": any(st.scale < 1.0 - _EPS for st in states),
    }
    return {
        "months": months_out,
        "typical_days": typical,
        "spare_solar": heat,
        "appliances": appliances,
        "summary": summary,
        "headline_starts": {k: d["start"] for k, d in decisions.items()},
    }


# --- sweeps -----------------------------------------------------------------
def willingness_sweep(inp: PlanInput, shares: tuple[float, ...] = (0.0, 0.25, 0.5, 0.75, 1.0)) -> list[dict[str, float | None]]:
    """F52: the same plan at several willingness levels."""
    out = []
    for s in shares:
        r = run_plan(PlanInput(**{**inp.__dict__, "willingness": s}))
        sm = r["summary"]
        out.append({
            "share_pct": round(s * 100),
            "self_consumption_pct": sm["self_consumption_after_pct"],
            "moved_kwh_day": sm["moved_kwh_day"],
            "value_net_billing_inr": sm["value_net_billing_inr"],
            "value_net_metering_inr": sm["value_net_metering_inr"],
        })
    return out


def catalog_json() -> list[dict[str, Any]]:
    """The appliance list for screens: sizes, defaults and what each needs."""
    return [
        {
            "key": a.key, "label": a.label, "kind": a.kind, "needs": a.needs, "hassle": a.hassle,
            "default_size": a.default_variant, "default_uses_per_week": a.default_uses_per_week,
            "loss_factor": a.loss_factor, "window": list(a.window), "tip": a.tip, "caution": a.caution,
            "sizes": [
                {"key": v.key, "label": v.label, "kwh_per_use": v.kwh_per_use, "run_hours": v.run_hours}
                for v in a.variants
            ],
        }
        for a in CATALOG
    ]


__all__ = [
    "ApplianceChoice",
    "EVENING_WINDOW",
    "MAX_FLEX_SHARE",
    "PlanInput",
    "TOU_WINDOW",
    "catalog_json",
    "clock",
    "run_plan",
    "willingness_sweep",
]
