"""Generator and scenario tests. Synthetic data only; scenario periods are compared to the persona's own baseline."""

from __future__ import annotations

import statistics
from dataclasses import fields
from datetime import date, datetime, time, timedelta

import pytest
from personas_mcp.generator import WINDOW_DAYS, generate_day, labels
from personas_mcp.models import DayRecord, Level
from personas_mcp.scenarios import PERSONAS

TODAY = date(2026, 12, 2)


TODAY2 = date(2026, 12, 5)  # a different weekday than TODAY
TODAYS = [TODAY, TODAY2]
todays = pytest.mark.parametrize("today", TODAYS, ids=lambda d: d.isoformat())


def rec(persona_id: str, days_ago: int, today: date = TODAY) -> DayRecord:
    record = generate_day(PERSONAS[persona_id], today - timedelta(days=days_ago), today)
    assert record is not None
    return record


def series(persona_id: str, field: str, lo: int, hi: int, today: date = TODAY) -> list[float]:
    """Values of `field` for days_ago lo..hi inclusive."""
    return [getattr(rec(persona_id, d, today), field) for d in range(lo, hi + 1)]


def sleep_h(persona_id: str, lo: int, hi: int, today: date = TODAY) -> list[float]:
    return [rec(persona_id, d, today).sleep_total_s / 3600 for d in range(lo, hi + 1)]


def comparable(record: DayRecord) -> dict:
    """Every metric, with calendar dates, timestamps and ids stripped (times become offsets from midnight)."""
    midnight = datetime.combine(record.day, time())
    out = {
        f.name: getattr(record, f.name)
        for f in fields(record)
        if f.name not in {"day", "sleep_start_local", "sleep_end_local", "activities"}
    }
    out["sleep_start_offset"] = record.sleep_start_local - midnight
    out["sleep_end_offset"] = record.sleep_end_local - midnight
    out["activities"] = [
        (a.type_key, a.name, a.start_local - midnight, a.duration_s, a.avg_hr, a.max_hr, a.training_load)
        for a in record.activities
    ]
    return out


# --------------------------------------------------------------------------- determinism


@pytest.mark.parametrize("pid", list(PERSONAS))
def test_generate_day_is_equal_on_repeated_calls(pid):
    assert rec(pid, 3) == rec(pid, 3)


def test_day_record_does_not_depend_on_which_days_were_generated_first():
    persona = PERSONAS["overreaching"]
    day = TODAY - timedelta(days=5)
    fresh = generate_day(persona, day, TODAY)
    for d in range(0, 40):  # generate lots of other days, in reverse order, first
        generate_day(persona, TODAY - timedelta(days=39 - d), TODAY)
    assert generate_day(persona, day, TODAY) == fresh


@pytest.mark.parametrize("pid", list(PERSONAS))
@pytest.mark.parametrize("days_ago", [0, 1, 2, 7, 15, 40, WINDOW_DAYS - 1])
def test_shifting_today_does_not_change_the_numbers(pid, days_ago):
    assert comparable(rec(pid, days_ago, TODAY)) == comparable(rec(pid, days_ago, TODAY2))


# --------------------------------------------------------------------------- window


def test_future_day_returns_none():
    assert generate_day(PERSONAS["steady"], TODAY + timedelta(days=1), TODAY) is None


def test_day_exactly_window_days_ago_returns_none():
    assert generate_day(PERSONAS["steady"], TODAY - timedelta(days=WINDOW_DAYS), TODAY) is None


def test_oldest_day_inside_window_returns_record():
    assert generate_day(PERSONAS["steady"], TODAY - timedelta(days=WINDOW_DAYS - 1), TODAY) is not None


def test_today_returns_record():
    assert generate_day(PERSONAS["steady"], TODAY, TODAY) is not None


# --------------------------------------------------------------------------- scenario intent


@todays
def test_getting_sick_resting_hr_clearly_above_own_baseline(today):
    base = statistics.median(series("getting_sick", "resting_hr", 10, 40, today))
    recent = statistics.median(series("getting_sick", "resting_hr", 0, 1, today))
    assert recent >= base + 4


@todays
def test_getting_sick_respiration_rises(today):
    base = statistics.median(series("getting_sick", "respiration_avg", 10, 40, today))
    recent = statistics.mean(series("getting_sick", "respiration_avg", 0, 1, today))
    assert recent >= base + 1.5


@todays
def test_getting_sick_has_no_activities_on_last_three_days(today):
    assert all(rec("getting_sick", d, today).activities == () for d in (0, 1, 2))


@todays
def test_getting_sick_still_trains_in_baseline_period(today):
    assert any(rec("getting_sick", d, today).activities for d in range(10, 40))


@todays
def test_overreaching_resting_hr_above_baseline(today):
    base = statistics.mean(series("overreaching", "resting_hr", 20, 40, today))
    recent = statistics.mean(series("overreaching", "resting_hr", 0, 2, today))
    assert recent >= base + 3


@todays
def test_overreaching_body_battery_at_wake_lower(today):
    base = statistics.mean(series("overreaching", "bb_wake", 20, 40, today))
    recent = statistics.mean(series("overreaching", "bb_wake", 0, 2, today))
    assert recent <= base - 10


@todays
def test_overreaching_workout_hr_is_lower_than_same_rotation_slots_earlier(today):
    persona = PERSONAS["overreaching"]

    def deviations(days: range) -> list[float]:
        out = []
        for d in days:
            if d % 7 > 3:
                continue  # compare only the rotation slots that occur in days_ago 0-3
            for a in rec("overreaching", d, today).activities:
                out.append(a.avg_hr - persona.rotation[d % 7].avg_hr)
        return out

    recent, earlier = deviations(range(0, 4)), deviations(range(21, 41))
    assert recent
    assert earlier
    assert statistics.median(recent) < statistics.median(earlier)


@todays
def test_poor_sleeper_sleeps_at_least_1_2_hours_less(today):
    base = statistics.median(sleep_h("poor_sleeper", 15, 40, today))
    recent = statistics.median(sleep_h("poor_sleeper", 0, 6, today))
    assert recent <= base - 1.2


@todays
def test_steady_has_no_three_day_resting_hr_spike(today):
    rhr = {d: rec("steady", d, today).resting_hr for d in range(WINDOW_DAYS)}
    for end in range(0, WINDOW_DAYS - 33):  # newest day of the stretch, with 30 days of history behind it
        med = statistics.median(rhr[d] for d in range(end + 3, end + 33))
        stretch = [rhr[end + i] for i in range(3)]
        assert not all(v >= med + 5 for v in stretch), (end, stretch, med)


@todays
def test_bounce_back_illness_period_elevated_vs_recent_days(today):
    ill = statistics.mean(series("bounce_back", "resting_hr", 9, 11, today))
    recent = statistics.mean(series("bounce_back", "resting_hr", 0, 4, today))
    assert ill >= recent + 4


@todays
def test_bounce_back_has_no_activities_while_ill(today):
    assert all(rec("bounce_back", d, today).activities == () for d in (9, 10, 11))


# --------------------------------------------------------------------------- labels


@pytest.mark.parametrize("pid", list(PERSONAS))
def test_labels_cover_whole_window(pid):
    out = labels(PERSONAS[pid], TODAY)
    assert len(out) == WINDOW_DAYS
    assert out[0].day == TODAY
    assert out[-1].day == TODAY - timedelta(days=WINDOW_DAYS - 1)


def level(pid: str, days_ago: int) -> Level:
    return labels(PERSONAS[pid], TODAY)[days_ago].level


@pytest.mark.parametrize(
    ("pid", "days_ago", "expected"),
    [
        ("getting_sick", 0, Level.RED),
        ("getting_sick", 1, Level.RED),
        ("getting_sick", 2, Level.YELLOW),
        ("getting_sick", 5, Level.GREEN),
        ("overreaching", 0, Level.RED),
        ("overreaching", 2, Level.RED),
        ("overreaching", 4, Level.YELLOW),
        ("overreaching", 10, Level.GREEN),
        ("poor_sleeper", 0, Level.YELLOW),
        ("poor_sleeper", 6, Level.YELLOW),
        ("poor_sleeper", 8, Level.GREEN),
        ("poor_sleeper", 20, Level.GREEN),
        ("bounce_back", 10, Level.RED),
        ("bounce_back", 12, Level.YELLOW),
        ("bounce_back", 7, Level.YELLOW),
        ("bounce_back", 2, Level.GREEN),
        ("bounce_back", 30, Level.GREEN),
    ],
)
def test_label_levels_match_scenario_definition(pid, days_ago, expected):
    assert level(pid, days_ago) == expected


def test_every_label_acceptable_set_contains_its_level():
    for pid, persona in PERSONAS.items():
        for lab in labels(persona, TODAY):
            assert lab.level in lab.acceptable, (pid, lab.day)


@pytest.mark.parametrize(
    ("pid", "days_ago", "level_", "acceptable"),
    [
        ("overreaching", 2, Level.RED, {Level.RED, Level.YELLOW}),
        ("overreaching", 4, Level.YELLOW, {Level.YELLOW}),
        ("poor_sleeper", 7, Level.GREEN, {Level.GREEN, Level.YELLOW}),
    ],
)
def test_label_acceptable_sets_on_boundary_days(pid, days_ago, level_, acceptable):
    lab = labels(PERSONAS[pid], TODAY)[days_ago]
    assert lab.level == level_
    assert lab.acceptable == frozenset(acceptable)


def test_steady_acceptable_is_exactly_green_every_day():
    assert all(lab.acceptable == frozenset({Level.GREEN}) for lab in labels(PERSONAS["steady"], TODAY))


def test_steady_is_all_green():
    assert {lab.level for lab in labels(PERSONAS["steady"], TODAY)} == {Level.GREEN}


# --------------------------------------------------------------------------- devices without HRV


@pytest.mark.parametrize("pid", [p for p, v in PERSONAS.items() if not v.has_hrv])
def test_persona_without_hrv_has_no_hrv_values(pid):
    assert all(rec(pid, d).hrv_night_avg is None for d in range(WINDOW_DAYS))


@pytest.mark.parametrize("pid", [p for p, v in PERSONAS.items() if v.has_hrv])
def test_persona_with_hrv_has_hrv_values(pid):
    assert all(rec(pid, d).hrv_night_avg is not None for d in range(10))
