from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.config import settings


def local_today(timezone_name: str | None = None) -> date:
    """Return today's date in the configured product timezone.

    Containers commonly run in UTC. Using an explicit timezone keeps the web API,
    Discord bot, and scheduled summary on the same calendar day.
    """

    name = timezone_name or settings.timezone
    try:
        timezone = ZoneInfo(name)
    except ZoneInfoNotFoundError as error:
        raise RuntimeError(f"Unknown NUTRIFLOW_TIMEZONE: {name}") from error
    return datetime.now(timezone).date()
