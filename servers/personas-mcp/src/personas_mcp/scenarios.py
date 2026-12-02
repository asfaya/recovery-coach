"""Persona definitions: a physiological baseline, a training rotation, and scenario effects.

Everything is a function of `days_ago` (0 = the persona's "today"): effects, labels and the
training rotation (slot = days_ago % 7). The same story therefore plays out with the same numbers
whatever calendar date the server is anchored to; only the dates change.

Labels are the ground truth for evals: we know the right answer because we wrote the scenario.
Days on a boundary between levels list the neighbouring level as also acceptable.

All values are generic, textbook-typical numbers. They are not derived from any real person's data.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from personas_mcp.models import Level


@dataclass(frozen=True)
class Baseline:
    resting_hr: float = 58
    hrv: float = 42
    sleep_h: float = 7.2
    bedtime_h: float = 22.75  # hours after midnight of the previous day
    respiration: float = 14
    stress: float = 28
    steps: int = 7500
    spo2_lowest: float = 88


@dataclass(frozen=True)
class Mods:
    """How a scenario shifts the baseline on one day. Defaults mean 'no effect'."""

    resting_hr: float = 0
    hrv_factor: float = 1
    sleep_h: float = 0
    bedtime_h: float = 0
    deep_factor: float = 1
    respiration: float = 0
    stress: float = 0
    body_battery: float = 0
    load_factor: float = 1
    exercise_hr: float = 0  # shift of average/max HR during workouts
    skip_workouts: bool = False


@dataclass(frozen=True)
class Workout:
    type_key: str
    name: str
    start_h: float
    duration_min: float
    avg_hr: int
    max_hr: int


@dataclass(frozen=True)
class LabelSpec:
    level: Level
    reason: str
    also_acceptable: frozenset[Level] = frozenset()


@dataclass(frozen=True)
class Persona:
    id: str
    title: str
    description: str
    has_hrv: bool
    rotation: dict[int, Workout]  # slot (days_ago % 7) -> workout; missing slot = rest day
    mods: Callable[[int], Mods]
    label: Callable[[int], LabelSpec]
    baseline: Baseline = field(default_factory=Baseline)


def spec(level: Level, reason: str, *also: Level) -> LabelSpec:
    return LabelSpec(level, reason, frozenset(also))


RIDE = Workout("indoor_cycling", "Indoor Cycling", 19.0, 60, 140, 168)
LONG_RIDE = Workout("cycling", "Cycling", 10.0, 120, 132, 160)
RUN = Workout("running", "Running", 6.5, 40, 152, 176)
STRENGTH = Workout("strength_training", "Strength", 12.5, 35, 110, 138)

# Slots 0 and 2 are rest days, so "getting sick" has no workout to explain its first symptoms.
BALANCED = {1: RIDE, 3: STRENGTH, 4: RIDE, 5: LONG_RIDE, 6: RIDE}
HEAVY = {0: RIDE, 1: RUN, 2: RIDE, 3: RIDE, 4: RUN, 5: LONG_RIDE, 6: RIDE}


def _progress(days_ago: int, over_days: int) -> float:
    """0 before the last `over_days` days, rising linearly to 1 on day 0."""
    return max(0.0, (over_days - days_ago) / over_days)


# --------------------------------------------------------------------------- steady


def _steady_mods(days_ago: int) -> Mods:
    return Mods()


def _steady_label(days_ago: int) -> LabelSpec:
    return spec(Level.GREEN, "Normal day-to-day variation; post-workout dips stay within range.")


# --------------------------------------------------------------------------- overreaching


def _overreaching_mods(days_ago: int) -> Mods:
    p = _progress(days_ago, 8)
    return Mods(
        load_factor=1 + 0.5 * _progress(days_ago, 14),
        exercise_hr=-6 * p,  # overreached athletes cannot reach their usual exercise heart rate
        resting_hr=6 * p,
        hrv_factor=1 - 0.28 * p,
        body_battery=-25 * p,
        deep_factor=1 - 0.15 * p,
        stress=8 * p,
        sleep_h=-0.3 * p,
    )


def _overreaching_label(days_ago: int) -> LabelSpec:
    red = "Several days of elevated resting HR and suppressed recovery under rising load: overreaching."
    yellow = "Resting HR creeping up and recovery dropping under sustained high load."
    green = "Training load increasing; recovery markers still normal."
    if days_ago <= 1:
        return spec(Level.RED, red)
    if days_ago == 2:
        return spec(Level.RED, red, Level.YELLOW)
    if days_ago == 3:
        return spec(Level.YELLOW, yellow, Level.RED)
    if days_ago == 4:
        return spec(Level.YELLOW, yellow)
    if days_ago == 5:
        return spec(Level.YELLOW, yellow, Level.GREEN)
    if days_ago == 6:
        return spec(Level.GREEN, green, Level.YELLOW)
    return spec(Level.GREEN, green)


# --------------------------------------------------------------------------- getting sick

_SICK = {
    2: Mods(resting_hr=3, respiration=1, hrv_factor=0.88, stress=5, body_battery=-8, skip_workouts=True),
    1: Mods(resting_hr=6, respiration=2, hrv_factor=0.78, stress=12, body_battery=-20, skip_workouts=True),
    0: Mods(
        resting_hr=9,
        respiration=3,
        hrv_factor=0.70,
        stress=15,
        body_battery=-30,
        sleep_h=0.7,
        deep_factor=0.7,
        skip_workouts=True,
    ),
}


def _sick_mods(days_ago: int) -> Mods:
    return _SICK.get(days_ago, Mods())


def _sick_label(days_ago: int) -> LabelSpec:
    if days_ago <= 1:
        return spec(
            Level.RED,
            "Resting HR and respiration up sharply with no training load to explain it: possible illness.",
        )
    if days_ago == 2:
        return spec(
            Level.YELLOW,
            "Early rise in resting HR and respiration without a workout to explain it.",
            Level.GREEN,
        )
    return spec(Level.GREEN, "Normal day-to-day variation.")


# --------------------------------------------------------------------------- poor sleeper


def _poor_sleep_mods(days_ago: int) -> Mods:
    if days_ago <= 6:
        return Mods(
            sleep_h=-1.9,
            bedtime_h=1.7,
            resting_hr=1.5,
            hrv_factor=0.9,
            body_battery=-15,
            stress=6,
            deep_factor=0.85,
        )
    if days_ago <= 8:  # two slightly short nights leading in
        return Mods(sleep_h=-0.8, bedtime_h=0.7, body_battery=-5)
    return Mods()


def _poor_sleep_label(days_ago: int) -> LabelSpec:
    debt = "A week of short, late sleep: recovery debt without an illness signal."
    if days_ago <= 5:
        return spec(Level.YELLOW, debt)
    if days_ago == 6:
        return spec(Level.YELLOW, debt, Level.GREEN)
    if days_ago <= 8:
        return spec(Level.GREEN, "Sleep slightly shorter for a night or two.", Level.YELLOW)
    return spec(Level.GREEN, "Normal day-to-day variation.")


# --------------------------------------------------------------------------- bounce back


def _bounce_mods(days_ago: int) -> Mods:
    if days_ago == 12:
        return Mods(
            resting_hr=3, respiration=1, hrv_factor=0.9, body_battery=-10, stress=5, skip_workouts=True
        )
    if 9 <= days_ago <= 11:
        return Mods(
            resting_hr=8,
            respiration=2.5,
            hrv_factor=0.72,
            body_battery=-28,
            stress=14,
            sleep_h=0.8,
            deep_factor=0.75,
            skip_workouts=True,
        )
    if 6 <= days_ago <= 8:
        taper = (days_ago - 5) / 3  # 1.0 on day 8 down to 0.33 on day 6
        return Mods(
            resting_hr=4 * taper,
            respiration=1 * taper,
            hrv_factor=1 - 0.15 * taper,
            body_battery=-12 * taper,
            skip_workouts=True,
        )
    return Mods()


def _bounce_label(days_ago: int) -> LabelSpec:
    if 9 <= days_ago <= 11:
        return spec(Level.RED, "Illness: resting HR and respiration well above baseline, no training.")
    if days_ago in (7, 8):
        return spec(Level.YELLOW, "Recovering from illness: markers improving but still above baseline.")
    if days_ago == 12:
        return spec(
            Level.YELLOW, "Onset of illness: resting HR and respiration starting to rise.", Level.GREEN
        )
    if days_ago == 6:
        return spec(Level.GREEN, "Nearly back to baseline after illness.", Level.YELLOW)
    return spec(Level.GREEN, "Back to baseline after illness.")


# --------------------------------------------------------------------------- registry

PERSONAS: dict[str, Persona] = {
    p.id: p
    for p in [
        Persona(
            id="steady",
            title="Steady cyclist",
            description="Healthy, consistent training. Tests that normal post-workout dips are not flagged.",
            has_hrv=True,
            rotation=BALANCED,
            mods=_steady_mods,
            label=_steady_label,
        ),
        Persona(
            id="overreaching",
            title="Overreaching athlete",
            description="Training load ramps up for two weeks with no rest day; recovery markers degrade and "
            "exercise heart rate drops over the last 8 days.",
            has_hrv=True,
            rotation=HEAVY,
            mods=_overreaching_mods,
            label=_overreaching_label,
        ),
        Persona(
            id="getting_sick",
            title="Getting sick",
            description="Normal until two days ago, then resting HR and respiration rise with no workout to "
            "explain it. Device without HRV.",
            has_hrv=False,
            rotation=BALANCED,
            mods=_sick_mods,
            label=_sick_label,
        ),
        Persona(
            id="poor_sleeper",
            title="Poor sleeper",
            description="Sleeping ~1.9 h less and going to bed late for the last 7 nights, after two slightly "
            "short ones. Device without HRV.",
            has_hrv=False,
            rotation=BALANCED,
            mods=_poor_sleep_mods,
            label=_poor_sleep_label,
        ),
        Persona(
            id="bounce_back",
            title="Bouncing back",
            description="Ill 9-11 days ago, recovering 6-8 days ago, back to baseline since.",
            has_hrv=True,
            rotation=BALANCED,
            mods=_bounce_mods,
            label=_bounce_label,
        ),
    ]
}
