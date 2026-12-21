from __future__ import annotations

from datetime import datetime, timezone

import app.time_utils as time_utils


def test_local_today_uses_explicit_timezone(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    instant = datetime(2026, 12, 20, 16, 30, tzinfo=timezone.utc)

    class FrozenDateTime:
        @classmethod
        def now(cls, target_timezone):  # type: ignore[no-untyped-def]
            return instant.astimezone(target_timezone)

    monkeypatch.setattr(time_utils, "datetime", FrozenDateTime)

    assert time_utils.local_today("UTC").isoformat() == "2026-12-20"
    assert time_utils.local_today("Asia/Taipei").isoformat() == "2026-12-21"
