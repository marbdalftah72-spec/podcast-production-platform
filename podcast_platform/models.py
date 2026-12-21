"""Core domain models for shows, episodes, guests, sponsors and tasks."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum

from .utils import format_duration, slugify


class EpisodeStatus(str, Enum):
    IDEA = "idea"
    DRAFT = "draft"
    RECORDING = "recording"
    EDITING = "editing"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class GuestStatus(str, Enum):
    PROSPECT = "prospect"
    INVITED = "invited"
    CONFIRMED = "confirmed"
    RECORDED = "recorded"
    DECLINED = "declined"


class TaskStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"


@dataclass
class Show:
    id: str
    title: str
    description: str
    host: str
    category: str = "technology"
    language: str = "en"
    website_url: str = ""
    artwork_url: str = ""
    explicit: bool = False
    author_email: str = ""
    created_at: str = ""
    tags: list = field(default_factory=list)

    @property
    def slug(self) -> str:
        return slugify(self.title)

    @property
    def feed_path(self) -> str:
        return f"/shows/{self.slug}/feed.xml"

    def to_dict(self) -> dict:
        data = asdict(self)
        data["slug"] = self.slug
        data["feed_path"] = self.feed_path
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Show":
        clean = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**clean)


@dataclass
class Segment:
    title: str
    start_seconds: int = 0
    duration_seconds: int = 0
    kind: str = "content"
    notes: str = ""

    @property
    def end_seconds(self) -> int:
        return self.start_seconds + self.duration_seconds

    def to_dict(self) -> dict:
        data = asdict(self)
        data["end_seconds"] = self.end_seconds
        data["start_label"] = format_duration(self.start_seconds)
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Segment":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class Episode:
    id: str
    show_id: str
    title: str
    description: str = ""
    number: int = 1
    season: int = 1
    status: str = EpisodeStatus.DRAFT.value
    duration_seconds: int = 0
    audio_url: str = ""
    audio_format: str = "mp3"
    file_size_mb: float = 0.0
    publish_date: str = ""
    recorded_date: str = ""
    guest_ids: list = field(default_factory=list)
    tags: list = field(default_factory=list)
    segments: list = field(default_factory=list)
    transcript: str = ""
    rating: float = 0.0
    downloads: int = 0
    explicit: bool = False
    created_at: str = ""

    @property
    def slug(self) -> str:
        return slugify(self.title)

    @property
    def is_published(self) -> bool:
        return self.status == EpisodeStatus.PUBLISHED.value

    @property
    def duration_label(self) -> str:
        return format_duration(self.duration_seconds)

    @property
    def duration_minutes(self) -> float:
        return round(self.duration_seconds / 60, 2)

    def segment_objects(self) -> list:
        return [s if isinstance(s, Segment) else Segment.from_dict(s) for s in self.segments]

    def to_dict(self) -> dict:
        data = asdict(self)
        data["segments"] = [s.to_dict() if isinstance(s, Segment) else Segment.from_dict(s).to_dict()
                            for s in self.segments]
        data.update(slug=self.slug, is_published=self.is_published,
                    duration_label=self.duration_label, duration_minutes=self.duration_minutes)
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Episode":
        clean = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        clean["segments"] = [Segment.from_dict(s) if isinstance(s, dict) else s
                             for s in clean.get("segments", [])]
        return cls(**clean)


@dataclass
class Guest:
    id: str
    name: str
    email: str = ""
    bio: str = ""
    expertise: list = field(default_factory=list)
    status: str = GuestStatus.PROSPECT.value
    website_url: str = ""
    available_dates: list = field(default_factory=list)
    episode_ids: list = field(default_factory=list)
    rating: float = 0.0
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Guest":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class Sponsor:
    id: str
    name: str
    contact_email: str = ""
    website_url: str = ""
    cpm_rate: float = 0.0
    budget: float = 0.0
    spent: float = 0.0
    active: bool = True

    @property
    def remaining_budget(self) -> float:
        return round(max(0.0, self.budget - self.spent), 2)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["remaining_budget"] = self.remaining_budget
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Sponsor":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class AdSlot:
    id: str
    episode_id: str
    sponsor_id: str
    position: str = "mid-roll"
    start_seconds: int = 0
    duration_seconds: int = 60
    impressions: int = 0
    revenue: float = 0.0

    @property
    def end_seconds(self) -> int:
        return self.start_seconds + self.duration_seconds

    def overlaps(self, other: "AdSlot") -> bool:
        return (self.episode_id == other.episode_id
                and self.start_seconds < other.end_seconds
                and other.start_seconds < self.end_seconds)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["end_seconds"] = self.end_seconds
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "AdSlot":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class DownloadEvent:
    episode_id: str
    date: str
    count: int = 1
    country: str = "unknown"
    platform: str = "web"
    completed: int = 0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "DownloadEvent":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class TranscriptLine:
    start_seconds: float
    end_seconds: float
    speaker: str
    text: str

    @property
    def duration_seconds(self) -> float:
        return round(max(0.0, self.end_seconds - self.start_seconds), 3)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["duration_seconds"] = self.duration_seconds
        return data


@dataclass
class ProductionTask:
    id: str
    episode_id: str
    title: str
    stage: str = "idea"
    assignee: str = ""
    status: str = TaskStatus.TODO.value
    due_date: str = ""
    estimate_minutes: int = 30

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "ProductionTask":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
