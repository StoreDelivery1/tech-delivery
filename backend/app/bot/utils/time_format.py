from datetime import datetime, timezone
from zoneinfo import ZoneInfo

KYIV = ZoneInfo("Europe/Kyiv")


def format_kyiv_time(value: datetime | None) -> str:
    """Format a naive UTC datetime (as stored in the DB) as HH:MM Kyiv time."""
    if value is None:
        return "—"
    return value.replace(tzinfo=timezone.utc).astimezone(KYIV).strftime("%H:%M")
