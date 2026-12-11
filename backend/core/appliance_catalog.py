"""Appliances that can be moved into the solar hours, with real-world limits.

``core/load_shift.py`` (F19-F24) keeps its own short appliance list for the
money model and is left as it is. This catalogue is richer: every appliance
has sizes, a usual run time, a window it can safely move into, how often it
runs in each season, what it loses when moved and what the household needs in
order to move it (someone at home, a timer, a car parked at home).

The numbers are typical Indian household values. Sources are listed in
``docs/LOAD-SHIFTING.md`` (section "Appliance data"):

- Washing machine: top-load 0.4-0.6 kWh in 45-60 min, front-load 0.8-1.2 kWh
  in 60-90 min (manufacturer and consumer guides, 2026).
- Dishwasher: 1,200-2,000 W for 90-120 min, 1.5-2.5 kWh a cycle.
- Water heater: about 2 kW; roughly 1.05 kWh a day of geyser use can be moved
  into solar hours in a measured set of Hyderabad homes (IIIT-H thesis).
- EV charger: 2-7 kW (3.3 kW is the common home AC charger).

Everything here is a default. The person can change the size and the number of
uses; the catalogue only supplies the starting point.
"""

from __future__ import annotations

from dataclasses import dataclass

KINDS = ("cycle", "thermal", "cooling", "ev", "pump")
#: What the household needs for the appliance to move.
NEEDS = ("load", "home", "vehicle", "none")


@dataclass(frozen=True)
class Variant:
    """One size of an appliance."""

    key: str
    label: str
    kwh_per_use: float
    run_hours: float

    @property
    def power_kw(self) -> float:
        return self.kwh_per_use / self.run_hours


@dataclass(frozen=True)
class FlexAppliance:
    key: str
    label: str
    kind: str
    variants: tuple[Variant, ...]
    default_variant: str
    default_uses_per_week: float
    #: ``(start_hour, weight)``: when people usually start it today.
    habitual_starts: tuple[tuple[float, float], ...]
    #: Earliest start and latest finish allowed when it is moved (clock hours).
    window: tuple[float, float]
    #: Use frequency by month, Jan..Dec, 1.0 = the "uses per week" the person chose.
    season: tuple[float, ...]
    #: Extra energy used when it is moved (heat lost from a tank, extra cooling).
    loss_factor: float
    needs: str
    #: How much routine change moving it asks for, 0 (none) to 3 (a lot).
    hassle: int
    tip: str
    caution: str = ""
    #: Longest it can be stretched by lowering its power (1 = fixed power).
    #: An EV charger can be set to a lower current, so a long charge can follow the sun.
    max_stretch: float = 1.0

    def variant(self, key: str | None) -> Variant:
        wanted = key or self.default_variant
        for v in self.variants:
            if v.key == wanted:
                return v
        raise KeyError(f"unknown size {wanted!r} for {self.key}; choose one of: {', '.join(v.key for v in self.variants)}")


_ALL_YEAR = (1.0,) * 12
_GEYSER_SEASON = (1.0, 0.85, 0.5, 0.3, 0.2, 0.2, 0.35, 0.35, 0.3, 0.45, 0.8, 1.0)
_AC_SEASON = (0.0, 0.1, 0.6, 1.0, 1.0, 1.0, 0.7, 0.7, 0.9, 0.7, 0.1, 0.0)

CATALOG: tuple[FlexAppliance, ...] = (
    FlexAppliance(
        key="washing_machine",
        label="Washing machine",
        kind="cycle",
        variants=(
            Variant("small", "Top-load, 6 kg", 0.5, 1.0),
            Variant("medium", "Front-load, 7 kg", 0.9, 1.5),
            Variant("large", "Large, hot wash", 1.4, 2.0),
        ),
        default_variant="medium",
        default_uses_per_week=5,
        habitual_starts=((7.0, 0.30), (8.0, 0.15), (11.0, 0.05), (18.0, 0.20), (19.0, 0.20), (20.0, 0.10)),
        window=(9.0, 16.5),
        season=_ALL_YEAR,
        loss_factor=0.0,
        needs="load",
        hassle=1,
        tip="Load it in the morning and set the delay-start so the cycle begins at the time shown.",
        caution="Do not leave wet clothes sitting for hours; pick a start so it finishes while someone is home.",
    ),
    FlexAppliance(
        key="dishwasher",
        label="Dishwasher",
        kind="cycle",
        variants=(
            Variant("small", "Compact", 1.0, 1.5),
            Variant("medium", "Standard", 1.6, 1.75),
            Variant("large", "Large, hot cycle", 2.2, 2.0),
        ),
        default_variant="medium",
        default_uses_per_week=7,
        habitual_starts=((9.5, 0.25), (14.0, 0.10), (21.5, 0.65)),
        window=(10.0, 17.0),
        season=_ALL_YEAR,
        loss_factor=0.0,
        needs="load",
        hassle=1,
        tip="Run it after lunch instead of after dinner. Stack dinner dishes for the next day's midday run.",
    ),
    FlexAppliance(
        key="water_heater",
        label="Water heater / geyser",
        kind="thermal",
        variants=(
            Variant("small", "15 litre, 1.5 kW", 1.1, 0.75),
            Variant("medium", "25 litre, 2 kW", 2.0, 1.0),
            Variant("large", "35 litre or more, 3 kW", 3.0, 1.25),
        ),
        default_variant="medium",
        default_uses_per_week=7,
        habitual_starts=((6.0, 0.45), (6.5, 0.20), (7.0, 0.20), (18.5, 0.15)),
        window=(10.5, 16.0),
        season=_GEYSER_SEASON,
        loss_factor=0.15,
        needs="none",
        hassle=2,
        tip="Heat the tank at midday on a timer and use the stored hot water in the evening or next morning.",
        caution="A tank loses some heat while it waits, so it uses about 15% more energy. Worth it mainly if solar would otherwise be wasted.",
    ),
    FlexAppliance(
        key="water_pump",
        label="Water pump (overhead tank)",
        kind="pump",
        variants=(
            Variant("small", "0.5 HP", 0.25, 0.67),
            Variant("medium", "1 HP", 0.4, 0.5),
            Variant("large", "1.5 HP or more", 0.9, 0.6),
        ),
        default_variant="medium",
        default_uses_per_week=7,
        habitual_starts=((6.0, 0.45), (18.0, 0.40), (12.0, 0.15)),
        window=(9.5, 16.0),
        season=_ALL_YEAR,
        loss_factor=0.0,
        needs="none",
        hassle=0,
        tip="Fill the tank at midday. A float switch or timer does it for you and the tank stores the water.",
    ),
    FlexAppliance(
        key="ac_precool",
        label="AC pre-cooling",
        kind="cooling",
        variants=(
            Variant("small", "1 ton", 1.6, 2.0),
            Variant("medium", "1.5 ton", 2.2, 2.0),
            Variant("large", "2 ton", 3.0, 2.0),
        ),
        default_variant="medium",
        default_uses_per_week=7,
        habitual_starts=((19.5, 0.35), (21.0, 0.45), (22.5, 0.20)),
        window=(13.0, 17.5),
        season=_AC_SEASON,
        loss_factor=0.25,
        needs="home",
        hassle=3,
        tip="Cool the bedroom for two hours in the afternoon, then run the AC less after dinner.",
        caution="Cooling in advance loses some of the cold, so it uses about 25% more energy. Only worth it when you are home.",
    ),
    FlexAppliance(
        key="ev_charging",
        label="Electric car charging",
        kind="ev",
        variants=(
            Variant("small", "About 30 km a charge", 4.0, 1.2),
            Variant("medium", "About 55 km a charge", 7.5, 2.3),
            Variant("large", "About 90 km a charge", 12.0, 3.6),
        ),
        default_variant="medium",
        default_uses_per_week=3,
        habitual_starts=((19.5, 0.40), (21.0, 0.35), (23.0, 0.25)),
        window=(9.5, 17.0),
        season=_ALL_YEAR,
        loss_factor=0.0,
        needs="vehicle",
        hassle=1,
        tip="Charge on the days the car stays home. Use the charger's schedule setting, and a lower charging current if it has one.",
        caution="This only works on days the car is parked at home in the daytime.",
        max_stretch=2.0,
    ),
    FlexAppliance(
        key="ev_two_wheeler",
        label="Electric scooter / bike charging",
        kind="ev",
        variants=(
            Variant("small", "About 1.5 kWh battery", 1.5, 3.0),
            Variant("medium", "About 2.5 kWh battery", 2.5, 4.5),
            Variant("large", "About 3.5 kWh battery", 3.5, 5.0),
        ),
        default_variant="medium",
        default_uses_per_week=4,
        habitual_starts=((20.0, 0.50), (22.0, 0.50)),
        window=(9.5, 17.0),
        season=_ALL_YEAR,
        loss_factor=0.0,
        needs="vehicle",
        hassle=1,
        tip="Plug it in after the morning ride if it stays home, or on the weekend.",
        caution="This only works on days the scooter is at home in the daytime.",
    ),
)

_BY_KEY = {a.key: a for a in CATALOG}


def get_flex(key: str) -> FlexAppliance:
    try:
        return _BY_KEY[key]
    except KeyError as exc:
        raise KeyError(f"unknown appliance {key!r}; choose one of: {', '.join(sorted(_BY_KEY))}") from exc


#: Chance that a shift is possible on a given day, by how often the home is occupied.
PRESENCE_CHANCE = {"mostly": 0.90, "sometimes": 0.50, "rarely": 0.15}
#: The same for a vehicle that has to be parked at home.
VEHICLE_CHANCE = {"mostly": 0.85, "sometimes": 0.40, "rarely": 0.15}
#: What a timer (delay-start, smart plug, charger schedule) lifts the chance to.
TIMER_CHANCE = 0.85


def availability(app: FlexAppliance, presence: str, automation: bool) -> float:
    """Share of days this appliance can actually be moved (0-1).

    Cycle appliances need someone to load them, but with a timer the load can
    be done before leaving. A vehicle has to be home, whatever the timer. Air
    conditioning needs someone home unless it can be started from a phone.
    """
    if presence not in PRESENCE_CHANCE:
        raise ValueError(f"presence must be one of {', '.join(PRESENCE_CHANCE)}")
    manual = PRESENCE_CHANCE[presence]
    if app.needs == "vehicle":
        return VEHICLE_CHANCE[presence]
    if app.needs == "none":
        return max(manual, 0.95) if automation else manual
    if app.needs == "home":
        return max(manual, 0.80) if automation else manual
    return max(manual, TIMER_CHANCE) if automation else manual  # "load"


__all__ = [
    "CATALOG",
    "FlexAppliance",
    "KINDS",
    "NEEDS",
    "PRESENCE_CHANCE",
    "TIMER_CHANCE",
    "VEHICLE_CHANCE",
    "Variant",
    "availability",
    "get_flex",
]
