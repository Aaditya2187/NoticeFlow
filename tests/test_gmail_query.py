from datetime import datetime, timedelta, timezone

from secondbrain.integrations.gmail import (
    _message_within_max_age,
    build_gmail_list_query,
)


def test_build_gmail_list_query_adds_recency():
    q = build_gmail_list_query("from:school.edu", max_age_days=4)
    assert "from:school.edu" in q
    assert "newer_than:4d" in q


def test_build_gmail_list_query_does_not_duplicate_recency():
    base = "from:school.edu newer_than:4d"
    assert build_gmail_list_query(base, max_age_days=4) == base


def test_message_within_max_age():
    recent = {
        "internalDate": str(int(datetime.now(timezone.utc).timestamp() * 1000)),
    }
    old = {
        "internalDate": str(
            int((datetime.now(timezone.utc) - timedelta(days=10)).timestamp() * 1000)
        ),
    }
    assert _message_within_max_age(recent, max_age_days=4) is True
    assert _message_within_max_age(old, max_age_days=4) is False
