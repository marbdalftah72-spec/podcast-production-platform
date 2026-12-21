"""Episode lifecycle service: draft to published to archived."""
from __future__ import annotations

from datetime import date

from .models import Episode, EpisodeStatus, Segment
from .utils import estimate_file_size_mb, parse_date, parse_duration
from .validation import (ConflictError, NotFoundError, require_nonempty,
                         validate_audio_format, validate_nonnegative_number,
                         validate_positive_int, validate_rating, validate_tags,
                         validate_url)

ALLOWED_TRANSITIONS = {
    "idea": {"draft", "archived"},
    "draft": {"recording", "editing", "scheduled", "published", "archived"},
    "recording": {"editing", "draft", "archived"},
    "editing": {"scheduled", "published", "draft", "archived"},
    "scheduled": {"published", "editing", "archived"},
    "published": {"archived"},
    "archived": {"draft"},
}


class EpisodeService:
    def __init__(self, max_duration_seconds: int = 4 * 3600):
        self._episodes: dict[str, Episode] = {}
        self._counter = 0
        self.max_duration_seconds = max_duration_seconds

    def _next_id(self) -> str:
        self._counter += 1
        while f"episode-{self._counter}" in self._episodes:
            self._counter += 1
        return f"episode-{self._counter}"

    def create_episode(self, show_id, title, description="", number=1, season=1,
                       duration_seconds=0, audio_url="", audio_format="mp3",
                       publish_date="", guest_ids=None, tags=None,
                       explicit=False, episode_id=None) -> Episode:
        show_id = require_nonempty(show_id, "show_id")
        title = require_nonempty(title, "title", min_length=2, max_length=250)
        number = validate_positive_int(number, "number", maximum=100000)
        season = validate_positive_int(season, "season", maximum=1000)
        duration = parse_duration(duration_seconds) if duration_seconds else 0
        if duration > self.max_duration_seconds:
            raise ConflictError(
                f"duration {duration}s exceeds maximum {self.max_duration_seconds}s")
        for existing in self._episodes.values():
            if (existing.show_id == show_id and existing.season == season
                    and existing.number == number
                    and existing.status != EpisodeStatus.ARCHIVED.value):
                raise ConflictError(
                    f"season {season} episode {number} already exists for {show_id}")
        episode = Episode(
            id=episode_id or self._next_id(), show_id=show_id, title=title,
            description=str(description or "").strip(), number=number, season=season,
            duration_seconds=duration,
            audio_url=validate_url(audio_url, "audio_url", allow_empty=True),
            audio_format=validate_audio_format(audio_format),
            file_size_mb=estimate_file_size_mb(duration) if duration else 0.0,
            publish_date=parse_date(publish_date).isoformat() if publish_date else "",
            guest_ids=list(guest_ids or []), tags=validate_tags(tags),
            explicit=bool(explicit), created_at=date.today().isoformat(),
        )
        if episode.id in self._episodes:
            raise ConflictError(f"episode id {episode.id!r} already exists")
        self._episodes[episode.id] = episode
        return episode

    def get_episode(self, episode_id: str) -> Episode:
        try:
            return self._episodes[episode_id]
        except KeyError:
            raise NotFoundError(f"episode {episode_id!r} not found") from None

    def list_episodes(self, show_id=None, status=None, season=None) -> list:
        episodes = list(self._episodes.values())
        if show_id:
            episodes = [e for e in episodes if e.show_id == show_id]
        if status:
            episodes = [e for e in episodes if e.status == str(status).lower()]
        if season is not None:
            episodes = [e for e in episodes if e.season == int(season)]
        return sorted(episodes, key=lambda e: (e.season, e.number, e.title.lower()))

    def transition(self, episode_id: str, new_status: str) -> Episode:
        episode = self.get_episode(episode_id)
        target = str(new_status).lower()
        if target not in {s.value for s in EpisodeStatus}:
            raise ConflictError(f"unknown episode status {target!r}")
        if target != episode.status and target not in ALLOWED_TRANSITIONS[episode.status]:
            raise ConflictError(f"cannot move episode from {episode.status} to {target}")
        episode.status = target
        return episode

    def publish(self, episode_id: str, publish_date=None, audio_url=None) -> Episode:
        episode = self.get_episode(episode_id)
        if audio_url:
            episode.audio_url = validate_url(audio_url, "audio_url")
        if not episode.audio_url:
            raise ConflictError("cannot publish an episode without an audio_url")
        if episode.duration_seconds <= 0:
            raise ConflictError("cannot publish an episode with zero duration")
        self.transition(episode_id, "published")
        episode.publish_date = (parse_date(publish_date).isoformat() if publish_date
                                else date.today().isoformat())
        return episode

    def schedule(self, episode_id: str, publish_date) -> Episode:
        episode = self.get_episode(episode_id)
        when = parse_date(publish_date)
        if when < date.today():
            raise ConflictError("cannot schedule an episode in the past")
        self.transition(episode_id, "scheduled")
        episode.publish_date = when.isoformat()
        return episode

    def archive(self, episode_id: str) -> Episode:
        return self.transition(episode_id, "archived")

    def update_episode(self, episode_id: str, **changes) -> Episode:
        episode = self.get_episode(episode_id)
        allowed = {"title", "description", "duration_seconds", "audio_url",
                   "audio_format", "tags", "transcript", "rating", "explicit",
                   "guest_ids", "recorded_date"}
        unknown = set(changes) - allowed
        if unknown:
            raise ConflictError(f"unknown episode fields: {sorted(unknown)}")
        for key, value in changes.items():
            if key == "title":
                value = require_nonempty(value, key, max_length=250)
            elif key == "duration_seconds":
                value = parse_duration(value)
                episode.file_size_mb = estimate_file_size_mb(value) if value else 0.0
            elif key == "audio_url":
                value = validate_url(value, key, allow_empty=True)
            elif key == "audio_format":
                value = validate_audio_format(value)
            elif key == "tags":
                value = validate_tags(value)
            elif key == "rating":
                value = validate_rating(value) if value else 0.0
            setattr(episode, key, value)
        return episode

    def add_segment(self, episode_id: str, title, start_seconds=0,
                    duration_seconds=0, kind="content", notes="") -> Segment:
        episode = self.get_episode(episode_id)
        segment = Segment(
            title=require_nonempty(title, "segment title", max_length=200),
            start_seconds=int(validate_nonnegative_number(start_seconds, "start_seconds")),
            duration_seconds=int(validate_nonnegative_number(duration_seconds, "duration_seconds")),
            kind=require_nonempty(kind, "kind", max_length=40).lower(),
            notes=str(notes or ""),
        )
        if episode.duration_seconds and segment.end_seconds > episode.duration_seconds:
            raise ConflictError("segment ends after the episode duration")
        episode.segments.append(segment)
        episode.segments.sort(key=lambda s: s.start_seconds if isinstance(s, Segment)
                              else s.get("start_seconds", 0))
        return segment

    def record_downloads(self, episode_id: str, count: int) -> Episode:
        episode = self.get_episode(episode_id)
        episode.downloads += validate_positive_int(count, "count")
        return episode

    def upcoming(self, show_id=None, today=None) -> list:
        reference = parse_date(today) if today else date.today()
        return [e for e in self.list_episodes(show_id=show_id, status="scheduled")
                if e.publish_date and parse_date(e.publish_date) >= reference]

    def published(self, show_id=None) -> list:
        return self.list_episodes(show_id=show_id, status="published")

    def total_duration_seconds(self, show_id=None, status=None) -> int:
        return sum(e.duration_seconds for e in self.list_episodes(show_id, status))

    def average_duration_seconds(self, show_id=None) -> float:
        episodes = self.list_episodes(show_id=show_id)
        if not episodes:
            return 0.0
        return round(sum(e.duration_seconds for e in episodes) / len(episodes), 2)

    def next_episode_number(self, show_id: str, season: int = 1) -> int:
        numbers = [e.number for e in self.list_episodes(show_id=show_id, season=season)]
        return max(numbers, default=0) + 1

    def search_episodes(self, query: str) -> list:
        needle = str(query).strip().lower()
        if not needle:
            return self.list_episodes()
        return [e for e in self.list_episodes()
                if needle in e.title.lower() or needle in e.description.lower()
                or needle in " ".join(e.tags) or needle in e.transcript.lower()]

    def delete_episode(self, episode_id: str) -> Episode:
        episode = self.get_episode(episode_id)
        del self._episodes[episode_id]
        return episode

    def count(self) -> int:
        return len(self._episodes)

    def export(self) -> list:
        return [e.to_dict() for e in self.list_episodes()]

    def import_episodes(self, rows: list) -> int:
        for row in rows:
            episode = Episode.from_dict(row)
            self._episodes[episode.id] = episode
        return len(rows)
