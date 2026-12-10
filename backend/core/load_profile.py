"""Hour-by-hour load-shifting profile (F34-F38).

``core/load_shift.py`` (F19-F24) answers *"what is shifting worth in rupees?"*
under Gujarat monthly net metering. It works on monthly totals, so it cannot
say *when* in the day to run an appliance. This module answers that second
question. It is purely additive: it reads the same appliance library and the
same generation figure, never changes the money model, and nothing else in
the system depends on it.

The hourly shapes (a typical daytime household demand curve and a sunny-day
solar curve for 6 AM-6 PM) are adapted from the load-shifting prototype the
partner team built (``solar_load_shifting_app/engine.py``). Everything else
differs: the shifted energy comes from the appliances the user picked instead
of a fixed 10.7 % of consumption, the daily generation comes from this
system's own forecast (so it follows the panel size and the month), and the
energy that does not fit is reported instead of silently dropped.

Formulas (``D`` = daily consumption, ``G`` = daily generation):

F34 Daytime demand per hour:   ``D x daytime_share x w_h / sum(w)``
F35 Solar per hour:            ``G x s_h / sum(s)``
F36 Solar headroom per hour:   ``max(solar_h - demand_h, 0)`` (inside the window)
F37 Placement:                 each appliance's shiftable kWh fills the headroom,
                               largest headroom first; what does not fit is
                               ``unplaced``
F38 Self-consumption:          ``sum(min(solar_h, demand_h)) / sum(solar_h)``,
                               before and after the shift

Important: moving a load into solar hours raises *self-consumption*. Under
monthly net metering that is only worth money when the unit would otherwise
have been exported at the low export rate, which is what ``load_shift`` values.
This module therefore reports energy and timing only, never a second rupee
figure.
"""

from __future__ import annotations

from dataclasses import dataclass

from .load_shift import ApplianceShift, get_appliance

#: Hour slots covered by the profile: 6 AM to 6 PM.
FIRST_HOUR = 6
LAST_HOUR = 18  # exclusive upper edge of the final slot
SLOTS = LAST_HOUR - FIRST_HOUR

#: Typical daytime household demand shape (percent per slot, sums to 100).
DEMAND_WEIGHTS: tuple[float, ...] = (3.5, 4.5, 6.0, 7.5, 9.0, 10.5, 11.0, 11.0, 10.5, 9.5, 9.0, 8.0)
#: Sunny-day solar output shape (relative units per slot).
SOLAR_SHAPE: tuple[float, ...] = (0.00, 0.10, 0.55, 1.20, 1.55, 1.75, 1.80, 1.65, 1.35, 0.85, 0.35, 0.05)

#: Share of a day's consumption that falls between 6 AM and 6 PM.
DEFAULT_DAYTIME_SHARE = 0.40
#: Default window the appliances are moved into (10 AM to 2 PM).
DEFAULT_WINDOW: tuple[int, int] = (10, 14)

_TOL = 1e-9


def hour_label(hour: int) -> str:
    """``7 -> '7-8 AM'``, ``11 -> '11 AM-12 PM'``."""

    def one(h: int) -> tuple[int, str]:
        suffix = "AM" if h % 24 < 12 else "PM"
        return (h % 12 or 12), suffix

    (a, sa), (b, sb) = one(hour), one(hour + 1)
    return f"{a}-{b} {sb}" if sa == sb else f"{a} {sa}-{b} {sb}"


@dataclass(frozen=True)
class ProfileInput:
    """What the hourly profile needs."""

    daily_consumption_kwh: float
    daily_generation_kwh: float
    shifts: tuple[ApplianceShift, ...]
    daytime_share: float = DEFAULT_DAYTIME_SHARE
    window: tuple[int, int] = DEFAULT_WINDOW

    def __post_init__(self) -> None:
        if self.daily_consumption_kwh <= 0:
            raise ValueError("daily_consumption_kwh must be > 0")
        if self.daily_generation_kwh < 0:
            raise ValueError("daily_generation_kwh must be >= 0")
        if not 0 < self.daytime_share < 1:
            raise ValueError("daytime_share must be in (0, 1)")
        start, end = self.window
        if not FIRST_HOUR <= start < end <= LAST_HOUR:
            raise ValueError(f"window must sit inside {FIRST_HOUR}-{LAST_HOUR} with start < end")


@dataclass(frozen=True)
class HourRow:
    hour: int
    label: str
    demand_kwh: float
    solar_kwh: float
    shifted_in_kwh: float
    demand_after_kwh: float
    import_before_kwh: float
    import_after_kwh: float
    export_before_kwh: float
    export_after_kwh: float
    in_window: bool


@dataclass(frozen=True)
class ApplianceSlot:
    """Where one appliance's shifted energy lands."""

    appliance_key: str
    label: str
    kwh_per_day: float
    placed_kwh: float
    unplaced_kwh: float
    #: ``[(hour, kwh), ...]`` for hours that received energy.
    hours: tuple[tuple[int, float], ...]
    #: Best single run window, e.g. ``"11 AM-1 PM"``; ``None`` if nothing fits.
    best_window: str | None
    #: Clock hours of ``best_window`` (24 h, end exclusive) so screens can format
    #: them in the user's language; ``None`` if nothing fits.
    window_start: int | None
    window_end: int | None


@dataclass(frozen=True)
class ProfileResult:
    rows: tuple[HourRow, ...]
    schedule: tuple[ApplianceSlot, ...]
    shiftable_kwh_per_day: float
    placed_kwh_per_day: float
    unplaced_kwh_per_day: float
    self_consumption_before_pct: float | None
    self_consumption_after_pct: float | None
    solar_headroom_kwh: float
    peak_hours: tuple[str, ...]
    notes: tuple[str, ...]


def _spread(weights: tuple[float, ...], total: float) -> list[float]:
    s = sum(weights)
    return [total * w / s for w in weights]


def _clock(hour: int) -> str:
    return f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"


def _best_run(got: dict[int, float]) -> tuple[int, int]:
    """The contiguous stretch of hours holding the most energy: ``(start, end)``, end exclusive."""
    runs: list[list[int]] = []
    for h in sorted(got):
        if runs and h == runs[-1][-1] + 1:
            runs[-1].append(h)
        else:
            runs.append([h])
    best = max(runs, key=lambda r: sum(got[h] for h in r))
    return best[0], best[-1] + 1


def build_profile(inputs: ProfileInput) -> ProfileResult:
    """F34-F38: hourly demand, solar, and where the shiftable loads fit."""
    demand = _spread(DEMAND_WEIGHTS, inputs.daily_consumption_kwh * inputs.daytime_share)
    solar = _spread(SOLAR_SHAPE, inputs.daily_generation_kwh)
    start, end = inputs.window
    in_window = [start <= FIRST_HOUR + i < end for i in range(SLOTS)]
    headroom = [max(solar[i] - demand[i], 0.0) if in_window[i] else 0.0 for i in range(SLOTS)]
    free = headroom[:]
    placed_by_hour = [0.0] * SLOTS

    # Biggest loads first, so a heater is not squeezed out by a washing machine.
    entries = []
    for shift in inputs.shifts:
        app = get_appliance(shift.appliance_key)
        entries.append((app, app.kwh_per_use * shift.uses_per_day * shift.shift_share))
    entries.sort(key=lambda e: e[1], reverse=True)

    schedule: list[ApplianceSlot] = []
    for app, kwh in entries:
        remaining = kwh
        got: dict[int, float] = {}
        for i in sorted(range(SLOTS), key=lambda k: free[k], reverse=True):
            if remaining <= _TOL or free[i] <= _TOL:
                break
            take = min(remaining, free[i])
            free[i] -= take
            placed_by_hour[i] += take
            got[FIRST_HOUR + i] = got.get(FIRST_HOUR + i, 0.0) + take
            remaining -= take
        hours = tuple(sorted(got.items()))
        run = _best_run(got) if got else None
        schedule.append(
            ApplianceSlot(
                appliance_key=app.key,
                label=app.label,
                kwh_per_day=kwh,
                placed_kwh=kwh - max(remaining, 0.0),
                unplaced_kwh=max(remaining, 0.0),
                hours=hours,
                best_window=f"{_clock(run[0])}-{_clock(run[1])}" if run else None,
                window_start=run[0] if run else None,
                window_end=run[1] if run else None,
            )
        )

    rows: list[HourRow] = []
    for i in range(SLOTS):
        after = demand[i] + placed_by_hour[i]
        rows.append(
            HourRow(
                hour=FIRST_HOUR + i,
                label=hour_label(FIRST_HOUR + i),
                demand_kwh=demand[i],
                solar_kwh=solar[i],
                shifted_in_kwh=placed_by_hour[i],
                demand_after_kwh=after,
                import_before_kwh=max(demand[i] - solar[i], 0.0),
                import_after_kwh=max(after - solar[i], 0.0),
                export_before_kwh=max(solar[i] - demand[i], 0.0),
                export_after_kwh=max(solar[i] - after, 0.0),
                in_window=in_window[i],
            )
        )

    total_solar = sum(solar)
    used_before = sum(min(solar[i], demand[i]) for i in range(SLOTS))
    used_after = sum(min(solar[i], demand[i] + placed_by_hour[i]) for i in range(SLOTS))
    shiftable = sum(kwh for _, kwh in entries)
    placed = sum(placed_by_hour)
    unplaced = max(shiftable - placed, 0.0)

    ranked = sorted(range(SLOTS), key=lambda i: headroom[i], reverse=True)
    peak = tuple(hour_label(FIRST_HOUR + i) for i in ranked[:3] if headroom[i] > _TOL)

    notes = [
        "Energy and timing only. The rupee value of shifting is on the money line "
        "above, because under monthly net metering a shifted unit only saves money "
        "when it would otherwise be exported at the low export rate.",
        "The hourly curves are typical shapes, not measurements of your home.",
    ]
    if shiftable <= _TOL:
        notes.append("Pick at least one appliance to see when to run it.")
    elif unplaced > 0.05:
        notes.append(
            f"About {unplaced:.1f} kWh/day does not fit inside the "
            f"{_clock(start)}-{_clock(end)} "
            "window: the panels are already needed for the rest of the house in "
            "those hours. A larger system or a later start would help."
        )
    if inputs.daily_generation_kwh <= _TOL:
        notes.append("No solar output expected, so nothing can be shifted.")

    return ProfileResult(
        rows=tuple(rows),
        schedule=tuple(schedule),
        shiftable_kwh_per_day=shiftable,
        placed_kwh_per_day=placed,
        unplaced_kwh_per_day=unplaced,
        self_consumption_before_pct=100.0 * used_before / total_solar if total_solar > _TOL else None,
        self_consumption_after_pct=100.0 * used_after / total_solar if total_solar > _TOL else None,
        solar_headroom_kwh=sum(headroom),
        peak_hours=peak,
        notes=tuple(notes),
    )
