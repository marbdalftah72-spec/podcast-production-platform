"""Publishing calendar: recurring dates, conflicts and slot suggestions."""
from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta

from .utils import parse_date, parse_datetime
from .validation import ValidationError

WEEKDAY_NAMES = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def weekday_number(name) -> int:
    if isinstance(name, int):
        if 0 <= name <= 6:
            return name
        raise ValidationError("weekday", "must be between 0 and 6")
    text = str(name).strip().lower()
    if text in WEEKDAY_NAMES:
        return WEEKDAY_NAMES.index(text)
    short = [d[:3] for d in WEEKDAY_NAMES]
    if text[:3] in short:
        return short.index(text[:3])
    raise ValidationError("weekday", f"unknown weekday {name!r}")


def next_publish_dates(start, weekday, count: int = 4, interval_weeks: int = 1) -> list:
    """Return the next ``count`` dates falling on ``weekday`` from ``start``."""
    if count <= 0 or interval_weeks <= 0:
        raise ValidationError("count", "count and interval_weeks must be positive")
    target = weekday_number(weekday)
    current = parse_date(start)
    offset = (target - current.weekday()) % 7
    first = current + timedelta(days=offset)
    return [first + timedelta(weeks=interval_weeks * i) for i in range(count)]


def is_business_day(day) -> bool:
    return parse_date(day).weekday() < 5


def add_business_days(start, days: int) -> date:
    current = parse_date(start)
    step = 1 if days >= 0 else -1
    remaining = abs(int(days))
    while remaining:
        current += timedelta(days=step)
        if is_business_day(current):
            remaining -= 1
    return current


def find_conflicts(events: list) -> list:
    """Events are dicts with title/start/end; returns overlapping pairs."""
    normalised = []
    for event in events:
        start = parse_datetime(event["start"])
        end = parse_datetime(event["end"])
        if end <= start:
            raise ValidationError("end", "event end must be after its start")
        normalised.append({"title": event.get("title", "event"), "start": start, "end": end})
    normalised.sort(key=lambda e: e["start"])
    conflicts = []
    for i, first in enumerate(normalised):
        for second in normalised[i + 1:]:
            if second["start"] >= first["end"]:
                break
            conflicts.append({"first": first["title"], "second": second["title"],
                              "overlap_start": max(first["start"], second["start"]).isoformat(),
                              "overlap_end": min(first["end"], second["end"]).isoformat()})
    return conflicts


def suggest_recording_slots(day, busy: list, slot_minutes: int = 60,
                            day_start_hour: int = 9, day_end_hour: int = 17) -> list:
    """Suggest free recording slots on a day given busy start/end dicts."""
    base = parse_date(day)
    cursor = datetime(base.year, base.month, base.day, day_start_hour)
    limit = datetime(base.year, base.month, base.day, day_end_hour)
    busy_ranges = sorted((parse_datetime(b["start"]), parse_datetime(b["end"])) for b in busy)
    slots = []
    while cursor + timedelta(minutes=slot_minutes) <= limit:
        slot_end = cursor + timedelta(minutes=slot_minutes)
        if not any(cursor < end and start < slot_end for start, end in busy_ranges):
            slots.append({"start": cursor.isoformat(), "end": slot_end.isoformat()})
            cursor = slot_end
        else:
            cursor += timedelta(minutes=15)
    return slots


def month_calendar(year: int, month: int, episodes: list) -> dict:
    """Map ISO dates in a month to episode titles scheduled/published then."""
    if not 1 <= month <= 12:
        raise ValidationError("month", "must be between 1 and 12")
    _, last_day = calendar.monthrange(year, month)
    result = {date(year, month, d).isoformat(): [] for d in range(1, last_day + 1)}
    for episode in episodes:
        publish = episode.get("publish_date") if isinstance(episode, dict) \
            else getattr(episode, "publish_date", "")
        title = episode.get("title") if isinstance(episode, dict) \
            else getattr(episode, "title", "")
        if publish in result:
            result[publish].append(title)
    return result


def production_deadlines(publish_day, record_days_before: int = 7,
                         edit_days_before: int = 3) -> dict:
    publish = parse_date(publish_day)
    return {
        "record_by": (publish - timedelta(days=record_days_before)).isoformat(),
        "edit_by": (publish - timedelta(days=edit_days_before)).isoformat(),
        "publish_on": publish.isoformat(),
        "promote_on": (publish + timedelta(days=1)).isoformat(),
    }


def days_until(day, today=None) -> int:
    reference = parse_date(today) if today else date.today()
    return (parse_date(day) - reference).days
