from datetime import datetime, timezone

from secondbrain.bot.date_edit import looks_like_date_correction, parse_manual_date


def test_looks_like_date_correction_phrases():
    assert looks_like_date_correction("day after tomorrow actually")
    assert looks_like_date_correction("actually next friday")
    assert looks_like_date_correction("15 June 2026")


def test_looks_like_date_correction_rejects_long_notice():
    assert not looks_like_date_correction("COL100 quiz tomorrow LH 114 register by friday " * 5)


def test_parse_day_after_tomorrow():
    base = datetime(2026, 6, 3, 10, 0, tzinfo=timezone.utc)
    parsed = parse_manual_date("day after tomorrow actually", "Asia/Kolkata", received_at=base)
    assert parsed is not None
    local = parsed.astimezone(timezone.utc)
    assert local.day == 5
    assert local.month == 6
