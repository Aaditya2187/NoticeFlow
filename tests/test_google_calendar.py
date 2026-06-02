from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from secondbrain.bot.date_edit import (
    apply_manual_date,
    parse_date_edit_message,
    parse_manual_date,
    resolve_edit_item_index,
)
from secondbrain.extraction.schemas_v1 import ExtractionItemV1
from secondbrain.integrations.google_calendar import _event_payload, _event_times
from secondbrain.reminders.offsets import offset_to_minutes_before, offsets_to_google_reminders


def test_event_times_deadline_only_uses_one_hour_window():
    ends = datetime(2026, 6, 12, 18, 29, tzinfo=timezone.utc)
    task = type("Task", (), {"starts_at": None, "ends_at": ends})()
    start, end = _event_times(task)
    assert end == ends
    assert start == ends - timedelta(hours=1)
    assert end > start


def test_event_times_equal_start_end_gets_extended():
    dt = datetime(2026, 6, 12, 18, 29, tzinfo=timezone.utc)
    task = type("Task", (), {"starts_at": dt, "ends_at": dt})()
    start, end = _event_times(task)
    assert start == dt
    assert end > start


def test_parse_date_edit_message_hint():
    item_num, text = parse_date_edit_message(">>> date 2: 15 june 2026", "Asia/Kolkata")
    assert item_num == 2
    assert "15 june" in text


def test_parse_manual_date_casual():
    dt = parse_manual_date("12th june 2026 5pm", "Asia/Kolkata")
    assert dt is not None
    local = dt.astimezone(ZoneInfo("Asia/Kolkata"))
    assert local.month == 6
    assert local.day == 12


def test_apply_manual_date_updates_item():
    item = ExtractionItemV1(
        kind="event",
        title="Quiz",
        category="quiz",
        ends_at="2026-06-01T00:00:00+05:30",
    )
    dt = datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc)
    apply_manual_date(item, dt, "Asia/Kolkata")
    assert item.ends_at_resolution is not None
    assert item.ends_at_resolution.is_ambiguous is False
    assert "Jun" in item.ends_at_resolution.recommended_label


def test_resolve_edit_item_index_pending_wins():
    assert resolve_edit_item_index(2, 0, [0, 1, 2]) == 0


def test_resolve_edit_item_index_by_number():
    assert resolve_edit_item_index(2, None, [0, 1, 2]) == 1


def test_offset_to_minutes_before():
    assert offset_to_minutes_before("-24h") == 1440
    assert offset_to_minutes_before("-2h") == 120
    assert offset_to_minutes_before("-5h") == 300


def test_offsets_to_google_reminders():
    block = offsets_to_google_reminders(["-24h", "-2h"])
    assert block["useDefault"] is False
    minutes = {o["minutes"] for o in block["overrides"]}
    assert minutes == {1440, 120}


def test_event_payload_includes_reminders():
    ends = datetime(2026, 6, 12, 18, 29, tzinfo=timezone.utc)
    task = type("Task", (), {
        "starts_at": None,
        "ends_at": ends,
        "title": "Quiz",
        "venue": None,
        "action_required": None,
        "registration_url": None,
    })()
    payload = _event_payload(task, "Asia/Kolkata", reminder_offsets=["-24h", "-2h"])
    assert "reminders" in payload
    assert payload["reminders"]["useDefault"] is False
