"""Input validation shared by every subsystem."""
from __future__ import annotations

import re
from urllib.parse import urlparse

CATEGORIES = {
    "arts", "business", "comedy", "education", "fiction", "history",
    "health", "music", "news", "science", "society", "sports",
    "technology", "true-crime", "other",
}
LANGUAGES = {"en", "ar", "es", "fr", "de", "it", "pt", "nl", "ja", "ko", "zh", "hi", "tr", "ru"}
AUDIO_FORMATS = {"mp3", "wav", "m4a", "ogg", "flac", "aac"}


class ValidationError(ValueError):
    """Raised when user supplied data fails a validation rule."""

    def __init__(self, field: str, message: str):
        self.field = field
        self.message = message
        super().__init__(f"{field}: {message}")


class NotFoundError(KeyError):
    """Raised when a requested record does not exist."""


class ConflictError(ValueError):
    """Raised when an operation conflicts with existing state."""


def require_nonempty(value, field: str, min_length: int = 1, max_length: int = 5000) -> str:
    text = "" if value is None else str(value).strip()
    if len(text) < min_length:
        raise ValidationError(field, f"must be at least {min_length} character(s)")
    if len(text) > max_length:
        raise ValidationError(field, f"must be at most {max_length} characters")
    return text


def validate_email(value, field: str = "email") -> str:
    text = require_nonempty(value, field, max_length=254).lower()
    if not re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text):
        raise ValidationError(field, "is not a valid email address")
    return text


def validate_url(value, field: str = "url", allow_empty: bool = False) -> str:
    if value is None or str(value).strip() == "":
        if allow_empty:
            return ""
        raise ValidationError(field, "must not be empty")
    text = str(value).strip()
    parsed = urlparse(text)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or "." not in parsed.netloc:
        raise ValidationError(field, "must be an http(s) URL with a host")
    if " " in text:
        raise ValidationError(field, "must not contain spaces")
    return text


def validate_slug(value, field: str = "slug") -> str:
    text = require_nonempty(value, field, max_length=120)
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", text):
        raise ValidationError(field, "must contain lowercase letters, digits and single hyphens")
    return text


def validate_category(value, field: str = "category") -> str:
    text = require_nonempty(value, field).lower().replace(" ", "-").replace("_", "-")
    if text not in CATEGORIES:
        raise ValidationError(field, f"must be one of {sorted(CATEGORIES)}")
    return text


def validate_language(value, field: str = "language") -> str:
    text = require_nonempty(value, field).lower()[:2]
    if text not in LANGUAGES:
        raise ValidationError(field, f"unsupported language code {text!r}")
    return text


def validate_positive_int(value, field: str, maximum: int | None = None) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError(field, "must be an integer") from None
    if isinstance(value, bool) or number <= 0:
        raise ValidationError(field, "must be a positive integer")
    if maximum is not None and number > maximum:
        raise ValidationError(field, f"must be at most {maximum}")
    return number


def validate_nonnegative_number(value, field: str, maximum: float | None = None) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(field, "must be a number") from None
    if number < 0:
        raise ValidationError(field, "must not be negative")
    if maximum is not None and number > maximum:
        raise ValidationError(field, f"must be at most {maximum}")
    return number


def validate_rating(value, field: str = "rating") -> float:
    number = validate_nonnegative_number(value, field)
    if number < 1 or number > 5:
        raise ValidationError(field, "must be between 1 and 5")
    return round(number, 2)


def validate_percentage(value, field: str = "percentage") -> float:
    number = validate_nonnegative_number(value, field)
    if number > 100:
        raise ValidationError(field, "must be between 0 and 100")
    return number


def validate_audio_format(value, field: str = "audio_format") -> str:
    text = require_nonempty(value, field).lower().lstrip(".")
    if text not in AUDIO_FORMATS:
        raise ValidationError(field, f"must be one of {sorted(AUDIO_FORMATS)}")
    return text


def validate_choice(value, choices, field: str) -> str:
    text = require_nonempty(value, field).lower()
    allowed = {str(c).lower() for c in choices}
    if text not in allowed:
        raise ValidationError(field, f"must be one of {sorted(allowed)}")
    return text


def validate_tags(value, field: str = "tags", maximum: int = 20) -> list:
    if value is None:
        return []
    if isinstance(value, str):
        raw = re.split(r"[,;]", value)
    else:
        raw = list(value)
    tags = []
    for item in raw:
        tag = re.sub(r"\s+", "-", str(item).strip().lower().lstrip("#"))
        if tag and tag not in tags:
            tags.append(tag)
    if len(tags) > maximum:
        raise ValidationError(field, f"at most {maximum} tags allowed")
    return tags
