"""Small time/date helpers. Stelly uses IST for the demo household."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def now_utc() -> datetime:
    return datetime.now(tz=timezone.utc)


def now_ist() -> datetime:
    return datetime.now(tz=IST)


def utc_iso(dt: datetime | None = None) -> str:
    value = dt or now_utc()
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def ist_today() -> date:
    return now_ist().date()


def ist_date_iso() -> str:
    return ist_today().isoformat()


def parse_time_string(value: str) -> time | None:
    """Accept 08:00, 8:00 AM, 20:00, 8 pm, 8pm."""
    if not value:
        return None
    cleaned = value.strip().lower().replace(".", "")
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I %p", "%I%p"):
        try:
            return datetime.strptime(cleaned, fmt).time()
        except ValueError:
            continue
    return None


def minutes_since_ist_midnight(value: time | None = None) -> int:
    target = value or now_ist().time()
    return target.hour * 60 + target.minute


def display_time_12h(value: str) -> str:
    parsed = parse_time_string(value)
    if not parsed:
        return value
    return parsed.strftime("%I:%M %p").lstrip("0")


def ist_date_time_label(value: datetime) -> str:
    local = value.astimezone(IST)
    return local.strftime("%d %b %Y, %I:%M %p").replace(" 0", " ")
