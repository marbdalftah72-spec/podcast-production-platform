"""Platform configuration with validation and JSON round-tripping."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .validation import ValidationError, validate_language, validate_url


@dataclass
class PlatformConfig:
    site_name: str = "Podcast Production Platform"
    base_url: str = "https://podcasts.example.com"
    default_language: str = "en"
    default_bitrate_kbps: int = 128
    max_episode_duration_seconds: int = 4 * 3600
    max_upload_mb: float = 500.0
    publish_weekday: int = 2  # Wednesday, Monday=0
    timezone_name: str = "UTC"
    currency: str = "USD"
    enable_analytics: bool = True
    enable_monetization: bool = True
    rss_item_limit: int = 100
    allowed_categories: list = field(default_factory=list)

    def validate(self) -> "PlatformConfig":
        if not self.site_name.strip():
            raise ValidationError("site_name", "must not be empty")
        validate_url(self.base_url, "base_url")
        self.base_url = self.base_url.rstrip("/")
        self.default_language = validate_language(self.default_language, "default_language")
        if not 32 <= int(self.default_bitrate_kbps) <= 320:
            raise ValidationError("default_bitrate_kbps", "must be between 32 and 320")
        if int(self.max_episode_duration_seconds) <= 0:
            raise ValidationError("max_episode_duration_seconds", "must be positive")
        if float(self.max_upload_mb) <= 0:
            raise ValidationError("max_upload_mb", "must be positive")
        if not 0 <= int(self.publish_weekday) <= 6:
            raise ValidationError("publish_weekday", "must be between 0 and 6")
        if len(str(self.currency)) != 3 or not str(self.currency).isalpha():
            raise ValidationError("currency", "must be a three letter code")
        self.currency = str(self.currency).upper()
        if int(self.rss_item_limit) <= 0:
            raise ValidationError("rss_item_limit", "must be positive")
        return self

    def episode_url(self, show_slug: str, episode_slug: str) -> str:
        return f"{self.base_url.rstrip('/')}/shows/{show_slug}/episodes/{episode_slug}"

    def feed_url(self, show_slug: str) -> str:
        return f"{self.base_url.rstrip('/')}/shows/{show_slug}/feed.xml"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "PlatformConfig":
        if not data:
            return cls().validate()
        clean = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**clean).validate()
