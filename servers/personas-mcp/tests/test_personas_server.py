"""Server and Garmin-shape tests, calling tools in-process."""

from __future__ import annotations

import asyncio
import json
from datetime import date, timedelta

import pytest
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import CallToolResult, TextContent
from personas_mcp import garmin_shapes as shapes
from personas_mcp.generator import WINDOW_DAYS, generate_day
from personas_mcp.models import DayRecord
from personas_mcp.scenarios import PERSONAS
from personas_mcp.server import build_server

TODAY = date(2026, 12, 2)
GMT_MINUS_LOCAL_MS = int(-shapes.TZ_OFFSET.total_seconds() * 1000)
INTRADAY_SLEEP_KEYS = ("sleepMovement", "sleepLevels", "sleepHeartRate", "sleepStress", "sleepBodyBattery")


def record_today() -> DayRecord:
    rec = generate_day(PERSONAS["steady"], TODAY, TODAY)
    assert rec is not None
    return rec


def call(persona_id: str, tool: str, args: dict | None = None):
    server = build_server(PERSONAS[persona_id], TODAY)

    async def run():
        result = await server.call_tool(tool, args or {})
        assert isinstance(result, CallToolResult)
        block = result.content[0]
        assert isinstance(block, TextContent)
        return json.loads(block.text)

    return asyncio.run(run())


# --------------------------------------------------------------------------- window via server


def test_list_activities_never_returns_activities_outside_window():
    acts = call(
        "steady", "list_activities", {"start_date": "2020-01-01", "end_date": "2030-01-01", "limit": 100}
    )
    assert acts
    oldest = TODAY - timedelta(days=WINDOW_DAYS - 1)
    for a in acts:
        d = date.fromisoformat(a["startTimeLocal"][:10])
        assert oldest <= d <= TODAY


def test_list_activities_default_is_most_recent_first():
    acts = call("steady", "list_activities")
    starts = [a["startTimeLocal"] for a in acts]
    assert starts == sorted(starts, reverse=True)


def test_list_activities_respects_limit():
    assert len(call("steady", "list_activities", {"limit": 3})) == 3


def test_list_activities_empty_for_future_range():
    assert call("steady", "list_activities", {"start_date": "2026-12-03", "end_date": "2026-12-10"}) == []


def test_get_sleep_single_future_day_raises_tool_error():
    with pytest.raises(ToolError):
        call("steady", "get_sleep", {"start_date": "2026-12-03"})


# --------------------------------------------------------------------------- HRV


@pytest.mark.parametrize("pid", [p for p, v in PERSONAS.items() if not v.has_hrv])
def test_get_hrv_returns_empty_object_without_hrv_device(pid):
    assert call(pid, "get_hrv", {"start_date": "2026-12-02"}) == {}


def test_get_hrv_range_returns_empty_object_without_hrv_device():
    assert call("getting_sick", "get_hrv", {"start_date": "2026-11-20", "end_date": "2026-12-02"}) == {}


def test_get_hrv_single_day_with_hrv_device_has_summary():
    out = call("steady", "get_hrv", {"start_date": "2026-12-02"})
    assert out["hrvSummary"]["calendarDate"] == "2026-12-02"
    assert isinstance(out["hrvSummary"]["lastNightAvg"], int)


def test_get_hrv_range_has_one_summary_per_day():
    out = call("steady", "get_hrv", {"start_date": "2026-11-28", "end_date": "2026-12-02"})
    assert len(out["hrvSummaries"]) == 5


# --------------------------------------------------------------------------- shapes


def test_sleep_total_equals_deep_light_rem():
    dto = call("steady", "get_sleep", {"start_date": "2026-12-02"})["dailySleepDTO"]
    assert (
        dto["sleepTimeSeconds"] == dto["deepSleepSeconds"] + dto["lightSleepSeconds"] + dto["remSleepSeconds"]
    )


def test_sleep_timestamps_are_int_epoch_ms():
    dto = call("steady", "get_sleep", {"start_date": "2026-12-02"})["dailySleepDTO"]
    for key in (
        "sleepStartTimestampGMT",
        "sleepEndTimestampGMT",
        "sleepStartTimestampLocal",
        "sleepEndTimestampLocal",
    ):
        assert isinstance(dto[key], int)
        assert not isinstance(dto[key], bool)
        assert dto[key] > 10**12  # milliseconds, not seconds


def test_sleep_gmt_is_local_shifted_by_the_configured_utc_offset():
    dto = call("steady", "get_sleep", {"start_date": "2026-12-02"})["dailySleepDTO"]
    assert dto["sleepStartTimestampGMT"] - dto["sleepStartTimestampLocal"] == GMT_MINUS_LOCAL_MS
    assert dto["sleepEndTimestampGMT"] - dto["sleepEndTimestampLocal"] == GMT_MINUS_LOCAL_MS


def test_sleep_matches_generated_record():
    rec = record_today()
    dto = call("steady", "get_sleep", {"start_date": "2026-12-02"})["dailySleepDTO"]
    assert dto["sleepTimeSeconds"] == rec.sleep_total_s
    assert dto["calendarDate"] == "2026-12-02"


def test_sleep_multi_day_returns_date_data_list():
    out = call("steady", "get_sleep", {"start_date": "2026-11-30", "end_date": "2026-12-02"})
    assert [e["date"] for e in out] == ["2026-11-30", "2026-12-01", "2026-12-02"]
    assert all(set(e) == {"date", "data"} for e in out)
    assert "dailySleepDTO" in out[0]["data"]


def test_sleep_single_day_returns_object_not_list():
    out = call("steady", "get_sleep", {"start_date": "2026-12-02"})
    assert isinstance(out, dict)
    assert "dailySleepDTO" in out


def test_sleep_defaults_to_today():
    out = call("steady", "get_sleep")
    assert out["dailySleepDTO"]["calendarDate"] == "2026-12-02"


def test_resting_heart_rate_metrics_path():
    out = call("steady", "get_resting_heart_rate", {"start_date": "2026-11-28", "end_date": "2026-12-02"})
    values = out["allMetrics"]["metricsMap"]["WELLNESS_RESTING_HEART_RATE"]
    assert [v["calendarDate"] for v in values] == [
        "2026-11-28",
        "2026-11-29",
        "2026-11-30",
        "2026-12-01",
        "2026-12-02",
    ]
    assert all(isinstance(v["value"], int) for v in values)


def test_resting_heart_rate_value_matches_record():
    rec = record_today()
    out = call("steady", "get_resting_heart_rate", {"start_date": "2026-12-02"})
    assert out["allMetrics"]["metricsMap"]["WELLNESS_RESTING_HEART_RATE"][0]["value"] == rec.resting_hr


def test_body_battery_is_flat_list_with_inline_date():
    out = call("steady", "get_body_battery", {"start_date": "2026-11-30", "end_date": "2026-12-02"})
    assert isinstance(out, list)
    assert [e["date"] for e in out] == ["2026-11-30", "2026-12-01", "2026-12-02"]
    assert "data" not in out[0]
    assert "bodyBatteryValuesArray" in out[0]


def test_body_battery_single_day_is_still_a_list():
    out = call("steady", "get_body_battery", {"start_date": "2026-12-02"})
    assert isinstance(out, list)
    assert len(out) == 1


def test_sleep_intraday_fields_are_placeholder_by_default():
    out = call("steady", "get_sleep", {"start_date": "2026-12-02"})
    for key in INTRADAY_SLEEP_KEYS:
        assert isinstance(out[key], str)
        assert "muestras omitidas" in out[key]
        assert out[key].startswith("[")


def test_sleep_intraday_fields_are_empty_lists_with_include_timeseries():
    out = call("steady", "get_sleep", {"start_date": "2026-12-02", "include_timeseries": True})
    for key in INTRADAY_SLEEP_KEYS:
        assert out[key] == []


def test_stress_intraday_placeholder_default_and_empty_when_requested():
    default = call("steady", "get_stress", {"start_date": "2026-12-02"})
    assert "muestras omitidas" in default["stressValuesArray"]
    full = call("steady", "get_stress", {"start_date": "2026-12-02", "include_timeseries": True})
    assert full["stressValuesArray"] == []


def test_placeholder_helper_mentions_count():
    assert shapes.placeholder(30).startswith("[30 muestras omitidas;")


def test_daily_summary_resting_hr_and_wake_body_battery():
    rec = record_today()
    out = call("steady", "get_daily_summary", {"start_date": "2026-12-02"})
    assert out["restingHeartRate"] == rec.resting_hr
    assert out["bodyBatteryAtWakeTime"] == rec.bb_wake


# --------------------------------------------------------------------------- errors


def test_get_sleep_range_over_31_days_raises_tool_error():
    with pytest.raises(ToolError):
        call("steady", "get_sleep", {"start_date": "2026-10-01", "end_date": "2026-11-01"})  # 32 days


def test_get_sleep_range_of_exactly_31_days_is_allowed():
    out = call("steady", "get_sleep", {"start_date": "2026-11-02", "end_date": "2026-12-02"})
    assert len(out) == 31


@pytest.mark.parametrize("tool", ["get_daily_summary", "get_stress", "get_body_battery"])
def test_other_31_day_tools_reject_longer_ranges(tool):
    with pytest.raises(ToolError):
        call("steady", tool, {"start_date": "2026-10-01", "end_date": "2026-11-01"})


def test_get_resting_heart_rate_allows_range_over_31_days():
    out = call("steady", "get_resting_heart_rate", {"start_date": "2026-09-01", "end_date": "2026-12-02"})
    assert len(out["allMetrics"]["metricsMap"]["WELLNESS_RESTING_HEART_RATE"]) == WINDOW_DAYS


def test_get_resting_heart_rate_range_over_366_days_raises_tool_error():
    with pytest.raises(ToolError):
        call("steady", "get_resting_heart_rate", {"start_date": "2025-01-01", "end_date": "2026-12-02"})


@pytest.mark.parametrize("bad", ["2026/12/02", "12-02-2026", "yesterday", "2026-12-2"])
def test_malformed_start_date_raises_tool_error(bad):
    with pytest.raises(ToolError):
        call("steady", "get_sleep", {"start_date": bad})


def test_malformed_end_date_raises_tool_error():
    with pytest.raises(ToolError):
        call("steady", "get_sleep", {"start_date": "2026-12-01", "end_date": "nope"})


def test_malformed_date_in_list_activities_raises_tool_error():
    with pytest.raises(ToolError):
        call("steady", "list_activities", {"start_date": "bad"})


def test_end_before_start_raises_tool_error():
    with pytest.raises(ToolError):
        call("steady", "get_sleep", {"start_date": "2026-12-02", "end_date": "2026-12-01"})


def test_impossible_calendar_date_raises_tool_error():
    with pytest.raises(ToolError):
        call("steady", "get_sleep", {"start_date": "2026-13-45"})


def test_get_hrv_single_out_of_window_date_raises_tool_error_with_hrv_device():
    with pytest.raises(ToolError):
        call("steady", "get_hrv", {"start_date": "2026-12-03"})


def test_get_hrv_single_out_of_window_date_returns_empty_without_hrv_device():
    assert call("getting_sick", "get_hrv", {"start_date": "2026-12-03"}) == {}


def test_body_battery_first_point_continues_from_previous_day():
    out = call("steady", "get_body_battery", {"start_date": "2026-11-30", "end_date": "2026-12-02"})
    assert len(out) == 3
    for prev, cur in zip(out, out[1:], strict=False):
        values = cur["bodyBatteryValuesArray"]
        assert values[0][1] == min(prev["bodyBatteryValuesArray"][-1][1], values[1][1])


def test_body_battery_continuity_does_not_depend_on_requested_range():
    wide = call("steady", "get_body_battery", {"start_date": "2026-11-30", "end_date": "2026-12-02"})
    alone = call("steady", "get_body_battery", {"start_date": "2026-12-02"})
    assert alone[0] == wide[-1]
