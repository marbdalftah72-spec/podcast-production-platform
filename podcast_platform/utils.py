"""Shared utility helpers: slugs, durations, dates, text and numbers."""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta


def slugify(text: str) -> str:
    """Convert arbitrary text into a URL-safe slug."""
    normalized = unicodedata.normalize("NFKD", str(text))
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text).strip("-").lower()
    slug = re.sub(r"-{2,}", "-", slug)
    return slug or "untitled"


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip()


def truncate(text: str, limit: int = 120, suffix: str = "...") -> str:
    text = normalize_whitespace(text)
    if limit < len(suffix):
        raise ValueError("limit must be at least the suffix length")
    if len(text) <= limit:
        return text
    return text[: limit - len(suffix)].rstrip() + suffix


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", str(text), flags=re.UNICODE))


def reading_time_minutes(text: str, words_per_minute: int = 180) -> float:
    if words_per_minute <= 0:
        raise ValueError("words_per_minute must be positive")
    return round(word_count(text) / words_per_minute, 2)


def format_duration(seconds: float) -> str:
    """Format seconds as MM:SS, or H:MM:SS when at least one hour."""
    total = int(round(float(seconds)))
    if total < 0:
        raise ValueError("duration cannot be negative")
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def parse_duration(value) -> int:
    """Parse seconds, MM:SS, H:MM:SS, '90m', '1h30m' or '45s' into seconds."""
    if isinstance(value, (int, float)):
        if value < 0:
            raise ValueError("duration cannot be negative")
        return int(value)
    text = str(value).strip().lower()
    if not text:
        raise ValueError("empty duration")
    if re.fullmatch(r"\d+(\.\d+)?", text):
        return int(float(text))
    if ":" in text:
        parts = text.split(":")
        if len(parts) not in (2, 3) or not all(p.isdigit() for p in parts):
            raise ValueError(f"invalid duration: {value!r}")
        numbers = [int(p) for p in parts]
        if len(numbers) == 2:
            minutes, secs = numbers
            if secs >= 60:
                raise ValueError("seconds part must be below 60")
            return minutes * 60 + secs
        hours, minutes, secs = numbers
        if minutes >= 60 or secs >= 60:
            raise ValueError("minutes and seconds parts must be below 60")
        return hours * 3600 + minutes * 60 + secs
    match = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", text)
    if not match or not any(match.groups()):
        raise ValueError(f"invalid duration: {value!r}")
    hours, minutes, secs = (int(g or 0) for g in match.groups())
    return hours * 3600 + minutes * 60 + secs


def parse_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value).strip()[:10])


def parse_datetime(value) -> datetime:
    if isinstance(value, datetime):
        return value
    text = str(value).strip().replace("Z", "+00:00")
    parsed = datetime.fromisoformat(text)
    return parsed.replace(tzinfo=None)


def add_days(value, days: int) -> date:
    return parse_date(value) + timedelta(days=int(days))


def days_between(start, end) -> int:
    return (parse_date(end) - parse_date(start)).days


def percentage_change(old: float, new: float) -> float:
    if old == 0:
        return 100.0 if new else 0.0
    return round((new - old) / abs(old) * 100.0, 2)


def clamp(value: float, low: float, high: float) -> float:
    if low > high:
        raise ValueError("low must not exceed high")
    return max(low, min(high, value))


def extract_hashtags(text: str) -> list:
    seen, result = set(), []
    for tag in re.findall(r"#([A-Za-z0-9_]+)", str(text)):
        lowered = tag.lower()
        if lowered not in seen:
            seen.add(lowered)
            result.append(lowered)
    return result


def extract_mentions(text: str) -> list:
    return list(dict.fromkeys(m.lower() for m in re.findall(r"@([A-Za-z0-9_]+)", str(text))))


def estimate_file_size_mb(duration_seconds: float, bitrate_kbps: float = 128) -> float:
    if duration_seconds < 0 or bitrate_kbps <= 0:
        raise ValueError("duration must be >= 0 and bitrate must be positive")
    return round(duration_seconds * bitrate_kbps * 1000 / 8 / 1_000_000, 3)


def chunked(items, size: int) -> list:
    if size <= 0:
        raise ValueError("size must be positive")
    items = list(items)
    return [items[i:i + size] for i in range(0, len(items), size)]


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    return numerator / denominator if denominator else default


def title_case_name(name: str) -> str:
    return " ".join(part.capitalize() for part in normalize_whitespace(name).split(" "))
