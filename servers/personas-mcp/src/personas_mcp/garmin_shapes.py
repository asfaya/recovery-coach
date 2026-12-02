"""Render DayRecords in the same JSON shapes garmin-mcp returns (raw Garmin Connect responses).

Only the fields a recovery assessment uses are filled in; the shapes and key names match what the
real tools return (mapped from a live account on 2026-12-02). Intraday series are never simulated:
they come back as the same "[N muestras omitidas ...]" placeholder garmin-mcp uses, or as an empty
list when `include_timeseries` is requested.

`get_hrv` shape is the best-known Garmin shape and is NOT verified against a real device (the
device used to map the shapes does not measure HRV). See ADR 0004.
"""

from __future__ import annotations

import statistics
from datetime import UTC, date, datetime, timedelta
from typing import Any

from personas_mcp.models import Activity, DayRecord

TZ_OFFSET = timedelta(hours=-5)  # personas live at a fixed UTC-5 (no DST) to exercise GMT vs Local
USER_PK = 100000001


def placeholder(n: int) -> str:
    return f"[{n} muestras omitidas; pedí include_timeseries=true para verlas]"


def series(n: int, include: bool) -> str | list:
    return [] if include else placeholder(n)


def _epoch_ms(dt: datetime) -> int:
    return int(dt.replace(tzinfo=UTC).timestamp() * 1000)


def gmt_ms(local: datetime) -> int:
    return _epoch_ms(local - TZ_OFFSET)


def local_ms(local: datetime) -> int:
    """Garmin's 'Local' timestamps: local wall-clock time encoded as if it were UTC."""
    return _epoch_ms(local)


def gmt_str(local: datetime) -> str:
    return (local - TZ_OFFSET).strftime("%Y-%m-%dT%H:%M:%S.0")


def local_str(local: datetime) -> str:
    return local.strftime("%Y-%m-%dT%H:%M:%S.0")


def _day_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime(day.year, day.month, day.day)
    return start, start + timedelta(days=1) - timedelta(seconds=1)


# --------------------------------------------------------------------------- sleep


def sleep(rec: DayRecord, include_timeseries: bool = False) -> dict[str, Any]:
    return {
        "dailySleepDTO": {
            "id": local_ms(rec.sleep_start_local),
            "userProfilePK": USER_PK,
            "calendarDate": rec.day.isoformat(),
            "sleepTimeSeconds": rec.sleep_total_s,
            "napTimeSeconds": 0,
            "sleepWindowConfirmed": True,
            "sleepWindowConfirmationType": "enhanced_confirmed_final",
            "sleepStartTimestampGMT": gmt_ms(rec.sleep_start_local),
            "sleepEndTimestampGMT": gmt_ms(rec.sleep_end_local),
            "sleepStartTimestampLocal": local_ms(rec.sleep_start_local),
            "sleepEndTimestampLocal": local_ms(rec.sleep_end_local),
            "autoSleepStartTimestampGMT": gmt_ms(rec.sleep_start_local),
            "autoSleepEndTimestampGMT": gmt_ms(rec.sleep_end_local),
            "sleepQualityTypePK": None,
            "sleepResultTypePK": None,
            "unmeasurableSleepSeconds": 0,
            "deepSleepSeconds": rec.deep_s,
            "lightSleepSeconds": rec.light_s,
            "remSleepSeconds": rec.rem_s,
            "awakeSleepSeconds": rec.awake_s,
            "deviceRemCapable": True,
            "retro": False,
            "averageSpO2Value": min(98, rec.spo2_lowest + 8),
            "lowestSpO2Value": rec.spo2_lowest,
            "highestSpO2Value": 99,
            "averageSpO2HRSleep": rec.resting_hr + 3,
            "spo2Threshold": 80,
            "averageRespirationValue": rec.respiration_avg,
            "lowestRespirationValue": rec.respiration_avg - 3,
            "highestRespirationValue": rec.respiration_avg + 4,
        },
        "sleepMovement": series(500, include_timeseries),
        "remSleepData": True,
        "sleepLevels": series(30, include_timeseries),
        "wellnessEpochSPO2DataDTOList": series(400, include_timeseries),
        "wellnessEpochRespirationDataDTOList": series(400, include_timeseries),
        "sleepHeartRate": series(200, include_timeseries),
        "sleepStress": series(150, include_timeseries),
        "sleepBodyBattery": series(150, include_timeseries),
        "skinTempDataExists": False,
        "bodyBatteryChange": rec.bb_charged,
        "restingHeartRate": rec.resting_hr,
    }


# --------------------------------------------------------------------------- resting HR


def resting_heart_rate(records: list[DayRecord], start: date, end: date) -> dict[str, Any]:
    return {
        "userProfileId": USER_PK,
        "statisticsStartDate": start.isoformat(),
        "statisticsEndDate": end.isoformat(),
        "allMetrics": {
            "metricsMap": {
                "WELLNESS_RESTING_HEART_RATE": [
                    {"value": r.resting_hr, "calendarDate": r.day.isoformat()} for r in records
                ]
            }
        },
        "groupedMetrics": None,
    }


# --------------------------------------------------------------------------- HRV


def hrv_summary(rec: DayRecord, history: list[DayRecord]) -> dict[str, Any] | None:
    """`history` = records before and including `rec`, oldest first, used for weekly avg and baseline."""
    if rec.hrv_night_avg is None:
        return None
    values = [r.hrv_night_avg for r in history if r.hrv_night_avg is not None]
    weekly = round(statistics.mean(values[-7:]))
    median = statistics.median(values[-21:])
    baseline = {
        "lowUpper": round(median * 0.80),
        "balancedLow": round(median * 0.88),
        "balancedUpper": round(median * 1.12),
        "markerValue": 0.5,
    }
    if weekly < baseline["lowUpper"]:
        status = "LOW"
    elif baseline["balancedLow"] <= weekly <= baseline["balancedUpper"]:
        status = "BALANCED"
    else:
        status = "UNBALANCED"
    return {
        "calendarDate": rec.day.isoformat(),
        "weeklyAvg": weekly,
        "lastNightAvg": rec.hrv_night_avg,
        "lastNight5MinHigh": round(rec.hrv_night_avg * 1.35),
        "baseline": baseline,
        "status": status,
        "feedbackPhrase": f"HRV_{status}",
        "createTimeStamp": local_str(rec.sleep_end_local),
    }


# --------------------------------------------------------------------------- body battery


def body_battery(rec: DayRecord, prev: DayRecord | None = None) -> dict[str, Any]:
    """`prev` = the previous day's record, so the curve is continuous across midnight."""
    start, end = _day_bounds(rec.day)
    wake = rec.sleep_end_local
    if prev is not None:
        midnight_level = min(prev.bb_low, rec.bb_wake)
    else:
        midnight_level = max(5, rec.bb_wake - round(rec.bb_charged * 0.8))
    points = [
        (start, midnight_level),
        (wake, rec.bb_wake),
        (start + timedelta(hours=13), round((rec.bb_wake + rec.bb_low) / 2)),
        (start + timedelta(hours=21), rec.bb_low),
        (end, rec.bb_low),
    ]
    return {
        "date": rec.day.isoformat(),
        "charged": rec.bb_charged,
        "drained": rec.bb_drained,
        "startTimestampGMT": gmt_str(start),
        "endTimestampGMT": gmt_str(end),
        "startTimestampLocal": local_str(start),
        "endTimestampLocal": local_str(end),
        "bodyBatteryValuesArray": [[gmt_ms(t), level] for t, level in points],
        "bodyBatteryValueDescriptorDTOList": [
            {"bodyBatteryValueDescriptorIndex": 0, "bodyBatteryValueDescriptorKey": "timestamp"},
            {"bodyBatteryValueDescriptorIndex": 1, "bodyBatteryValueDescriptorKey": "bodyBatteryLevel"},
        ],
    }


# --------------------------------------------------------------------------- stress


def stress(rec: DayRecord, include_timeseries: bool = False) -> dict[str, Any]:
    start, end = _day_bounds(rec.day)
    return {
        "userProfilePK": USER_PK,
        "calendarDate": rec.day.isoformat(),
        "startTimestampGMT": gmt_str(start),
        "endTimestampGMT": gmt_str(end),
        "startTimestampLocal": local_str(start),
        "endTimestampLocal": local_str(end),
        "maxStressLevel": rec.stress_max,
        "avgStressLevel": rec.stress_avg,
        "stressChartValueOffset": 1,
        "stressChartYAxisOrigin": -1,
        "stressValueDescriptorsDTOList": [
            {"index": 0, "key": "timestamp"},
            {"index": 1, "key": "stressLevel"},
        ],
        "stressValuesArray": series(480, include_timeseries),
        "bodyBatteryValueDescriptorsDTOList": [
            {"bodyBatteryValueDescriptorIndex": i, "bodyBatteryValueDescriptorKey": k}
            for i, k in enumerate(
                ["timestamp", "bodyBatteryStatus", "bodyBatteryLevel", "bodyBatteryVersion"]
            )
        ],
        "bodyBatteryValuesArray": series(480, include_timeseries),
    }


# --------------------------------------------------------------------------- daily summary


def daily_summary(rec: DayRecord, last_seven_rhr: list[int]) -> dict[str, Any]:
    start, end = _day_bounds(rec.day)
    active_kcal = round(sum(a.duration_s / 60 * a.avg_hr / 12 for a in rec.activities) + rec.steps * 0.04)
    vigorous = round(sum(a.duration_s / 60 for a in rec.activities if a.avg_hr >= 140))
    moderate = round(sum(a.duration_s / 60 for a in rec.activities if a.avg_hr < 140))
    return {
        "userProfileId": USER_PK,
        "calendarDate": rec.day.isoformat(),
        "totalKilocalories": 1700 + active_kcal,
        "activeKilocalories": active_kcal,
        "bmrKilocalories": 1700,
        "totalSteps": rec.steps,
        "totalDistanceMeters": round(rec.steps * 0.75),
        "dailyStepGoal": 10000,
        "wellnessStartTimeGmt": gmt_str(start),
        "wellnessEndTimeGmt": gmt_str(end),
        "wellnessStartTimeLocal": local_str(start),
        "wellnessEndTimeLocal": local_str(end),
        "sleepingSeconds": rec.sleep_total_s,
        "moderateIntensityMinutes": moderate,
        "vigorousIntensityMinutes": vigorous,
        "intensityMinutesGoal": 150,
        "minHeartRate": rec.resting_hr - 4,
        "maxHeartRate": max([a.max_hr for a in rec.activities], default=rec.resting_hr + 60),
        "restingHeartRate": rec.resting_hr,
        "lastSevenDaysAvgRestingHeartRate": round(statistics.mean(last_seven_rhr)),
        "averageStressLevel": rec.stress_avg,
        "maxStressLevel": rec.stress_max,
        "stressQualifier": "BALANCED" if rec.stress_avg < 40 else "STRESSFUL",
        "bodyBatteryChargedValue": rec.bb_charged,
        "bodyBatteryDrainedValue": rec.bb_drained,
        "bodyBatteryHighestValue": rec.bb_high,
        "bodyBatteryLowestValue": rec.bb_low,
        "bodyBatteryMostRecentValue": rec.bb_low,
        "bodyBatteryDuringSleep": rec.bb_charged,
        "bodyBatteryAtWakeTime": rec.bb_wake,
        "bodyBatteryVersion": 3,
        "averageSpo2": min(98, rec.spo2_lowest + 8),
        "lowestSpo2": rec.spo2_lowest,
        "avgWakingRespirationValue": rec.respiration_avg,
        "highestRespirationValue": rec.respiration_avg + 6,
        "lowestRespirationValue": rec.respiration_avg - 4,
        "source": "GARMIN",
        "includesWellnessData": True,
        "includesActivityData": bool(rec.activities),
        "privacyProtected": False,
    }


# --------------------------------------------------------------------------- activities


def activity(a: Activity) -> dict[str, Any]:
    indoor = a.type_key in {"indoor_cycling", "strength_training"}
    speed = 0.0 if indoor else 2.9
    return {
        "activityType": a.type_key,
        "activityId": a.activity_id,
        "activityName": a.name,
        "startTimeLocal": a.start_local.strftime("%Y-%m-%d %H:%M:%S"),
        "duration": a.duration_s,
        "movingDuration": 0.0 if indoor else a.duration_s,
        "distance": round(a.duration_s * speed, 1),
        "calories": round(a.duration_s / 60 * a.avg_hr / 12),
        "averageHR": a.avg_hr,
        "maxHR": a.max_hr,
        "averageSpeed": speed,
    }
