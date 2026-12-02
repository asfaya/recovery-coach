"""Domain records produced by the generator, before they are shaped like Garmin responses."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


class Level(StrEnum):
    GREEN = "green"
    YELLOW = "yellow"
    RED = "red"


@dataclass(frozen=True)
class Activity:
    activity_id: int
    type_key: str
    name: str
    start_local: datetime
    duration_s: float
    avg_hr: int
    max_hr: int
    training_load: float  # generator-internal: drives next-day effects; Garmin's list does not expose it


@dataclass(frozen=True)
class DayRecord:
    """One day of metrics. Sleep belongs to the night that ended on `day` (Garmin convention)."""

    day: date
    resting_hr: int
    hrv_night_avg: int | None  # None when the persona's device does not measure HRV
    sleep_start_local: datetime
    sleep_end_local: datetime
    deep_s: int
    light_s: int
    rem_s: int
    awake_s: int
    respiration_avg: int
    spo2_lowest: int
    bb_wake: int
    bb_high: int
    bb_low: int
    bb_charged: int
    bb_drained: int
    stress_avg: int
    stress_max: int
    steps: int
    activities: tuple[Activity, ...]

    @property
    def sleep_total_s(self) -> int:
        return self.deep_s + self.light_s + self.rem_s


@dataclass(frozen=True)
class Label:
    """Ground truth for one persona-day, known because we generated the scenario. Never served via MCP."""

    day: date
    level: Level
    reason: str
    acceptable: frozenset[Level]  # `level` plus a neighbouring level on boundary days
