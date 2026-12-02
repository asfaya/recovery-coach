"""Turns a persona into day-by-day metrics with realistic correlations.

Determinism: every random draw comes from a generator seeded with (persona, days_ago), and the
training rotation is keyed by days_ago too. A persona's numbers are therefore identical whatever
range is requested, in whatever order, and whatever calendar date is "today"; only dates shift.

Physiology modelled (deliberately simple, but in the right direction):
- Hard training raises next-day resting HR, lowers HRV and wake Body Battery (strain from the
  previous two days).
- Short or shallow sleep lowers wake Body Battery.
- Scenario `Mods` (illness, overreaching, sleep debt) shift everything on top of that.
"""

from __future__ import annotations

import random
import zlib
from datetime import date, datetime, time, timedelta

from personas_mcp.models import Activity, DayRecord, Label
from personas_mcp.scenarios import Persona

WINDOW_DAYS = 90  # how much history a persona has, ending on its "today"


def _rng(*parts: object) -> random.Random:
    return random.Random(":".join(str(p) for p in parts))


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def in_window(day: date, today: date) -> bool:
    return 0 <= (today - day).days < WINDOW_DAYS


def activities_for(persona: Persona, day: date, today: date) -> tuple[Activity, ...]:
    if not in_window(day, today):
        return ()
    days_ago = (today - day).days
    mods = persona.mods(days_ago)
    plan = persona.rotation.get(days_ago % 7)
    if plan is None or mods.skip_workouts:
        return ()
    rng = _rng(persona.id, "activity", days_ago)
    duration_min = plan.duration_min * mods.load_factor * rng.uniform(0.9, 1.1)
    avg_hr = round(plan.avg_hr + mods.exercise_hr + rng.gauss(0, 3))
    max_hr = max(avg_hr + 15, round(plan.max_hr + mods.exercise_hr + rng.gauss(0, 3)))
    start = datetime.combine(day, time()) + timedelta(hours=plan.start_h + rng.uniform(-0.25, 0.25))
    return (
        Activity(
            activity_id=zlib.crc32(f"{persona.id}:{day.isoformat()}".encode()) % 10**10,
            type_key=plan.type_key,
            name=plan.name,
            start_local=start.replace(microsecond=0, second=0),
            duration_s=round(duration_min * 60, 1),
            avg_hr=avg_hr,
            max_hr=max_hr,
            training_load=duration_min * max(0, avg_hr - 60) / 40,
        ),
    )


def _load(persona: Persona, day: date, today: date) -> float:
    return sum(a.training_load for a in activities_for(persona, day, today))


def generate_day(persona: Persona, day: date, today: date) -> DayRecord | None:
    """Metrics for `day`, or None if the day is outside the persona's history or in the future."""
    if not in_window(day, today):
        return None
    b = persona.baseline
    mods = persona.mods((today - day).days)
    rng = _rng(persona.id, "day", (today - day).days)

    strain = _load(persona, day - timedelta(days=1), today) + 0.4 * _load(
        persona, day - timedelta(days=2), today
    )

    resting_hr = round(b.resting_hr + mods.resting_hr + strain / 90 + rng.gauss(0, 1))
    hrv = None
    if persona.has_hrv:
        hrv = round(b.hrv * mods.hrv_factor * (1 - strain / 1500) * (1 + rng.gauss(0, 0.06)))

    # Sleep: the night that ENDED on `day`, starting the previous evening.
    sleep_h = _clamp(b.sleep_h + mods.sleep_h + rng.gauss(0, 0.35), 3.5, 10.5)
    bedtime_h = b.bedtime_h + mods.bedtime_h + rng.gauss(0, 0.3)
    asleep_s = round(sleep_h * 3600)
    deep_s = round(asleep_s * _clamp(0.17 * mods.deep_factor * (1 + rng.gauss(0, 0.1)), 0.05, 0.3))
    rem_s = round(asleep_s * _clamp(0.22 + rng.gauss(0, 0.02), 0.1, 0.3))
    light_s = asleep_s - deep_s - rem_s
    awake_s = round(max(60, rng.gauss(300 + (1 - mods.deep_factor) * 900, 120)))
    sleep_start = datetime.combine(day - timedelta(days=1), time()) + timedelta(hours=bedtime_h)
    sleep_start = sleep_start.replace(second=0, microsecond=0)
    sleep_end = sleep_start + timedelta(seconds=asleep_s + awake_s)

    respiration = round(b.respiration + mods.respiration + rng.gauss(0, 0.4))
    spo2_lowest = round(_clamp(b.spo2_lowest - mods.respiration * 1.5 + rng.gauss(0, 2), 70, 96))

    bb_wake = round(
        _clamp(
            68
            + (sleep_h - b.sleep_h) * 9
            + (mods.deep_factor - 1) * 40
            - strain / 10
            + mods.body_battery
            - (resting_hr - b.resting_hr) * 1.5
            + rng.gauss(0, 5),
            5,
            100,
        )
    )
    today_load = _load(persona, day, today)
    bb_low = round(_clamp(bb_wake - 40 - today_load / 4 + rng.gauss(0, 6), 5, bb_wake))
    bb_charged = round(_clamp(bb_wake - 20 + rng.gauss(0, 5), 0, 100))
    bb_drained = bb_wake - bb_low + round(abs(rng.gauss(0, 3)))

    stress_avg = round(_clamp(b.stress + mods.stress + rng.gauss(0, 4), 5, 95))
    stress_max = round(_clamp(stress_avg + rng.uniform(45, 65), stress_avg, 99))
    steps = round(b.steps * rng.uniform(0.7, 1.3) * (0.5 if mods.skip_workouts else 1))

    return DayRecord(
        day=day,
        resting_hr=resting_hr,
        hrv_night_avg=hrv,
        sleep_start_local=sleep_start,
        sleep_end_local=sleep_end,
        deep_s=deep_s,
        light_s=light_s,
        rem_s=rem_s,
        awake_s=awake_s,
        respiration_avg=respiration,
        spo2_lowest=spo2_lowest,
        bb_wake=bb_wake,
        bb_high=bb_wake,
        bb_low=bb_low,
        bb_charged=bb_charged,
        bb_drained=bb_drained,
        stress_avg=stress_avg,
        stress_max=stress_max,
        steps=steps,
        activities=activities_for(persona, day, today),
    )


def labels(persona: Persona, today: date) -> list[Label]:
    """Ground-truth verdicts for the whole history. For evals only; never exposed through MCP."""
    out = []
    for days_ago in range(WINDOW_DAYS):
        s = persona.label(days_ago)
        out.append(
            Label(
                day=today - timedelta(days=days_ago),
                level=s.level,
                reason=s.reason,
                acceptable=frozenset({s.level}) | s.also_acceptable,
            )
        )
    return out
