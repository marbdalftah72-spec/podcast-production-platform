"""Audience analytics: downloads, completion, growth and breakdowns."""
from __future__ import annotations

from collections import Counter, defaultdict

from .models import DownloadEvent
from .utils import parse_date, percentage_change, safe_divide
from .validation import validate_nonnegative_number, validate_positive_int


class AnalyticsService:
    def __init__(self):
        self._events: list[DownloadEvent] = []

    def record(self, episode_id, day, count=1, country="unknown",
               platform="web", completed=0) -> DownloadEvent:
        event = DownloadEvent(
            episode_id=str(episode_id),
            date=parse_date(day).isoformat(),
            count=validate_positive_int(count, "count"),
            country=str(country or "unknown").strip() or "unknown",
            platform=str(platform or "web").strip().lower() or "web",
            completed=int(validate_nonnegative_number(completed, "completed")),
        )
        if event.completed > event.count:
            raise ValueError("completed cannot exceed count")
        self._events.append(event)
        return event

    def events(self) -> list:
        return list(self._events)

    def total_downloads(self, episode_id=None) -> int:
        return sum(e.count for e in self._events
                   if episode_id is None or e.episode_id == episode_id)

    def completion_rate(self, episode_id=None) -> float:
        relevant = [e for e in self._events
                    if episode_id is None or e.episode_id == episode_id]
        return round(safe_divide(sum(e.completed for e in relevant),
                                 sum(e.count for e in relevant)) * 100, 2)

    def downloads_by_episode(self) -> dict:
        totals: Counter = Counter()
        for event in self._events:
            totals[event.episode_id] += event.count
        return dict(totals.most_common())

    def top_episodes(self, limit: int = 5) -> list:
        return [{"episode_id": episode_id, "downloads": downloads,
                 "completion_rate": self.completion_rate(episode_id)}
                for episode_id, downloads in list(self.downloads_by_episode().items())[:limit]]

    def breakdown(self, field: str) -> dict:
        if field not in ("country", "platform"):
            raise ValueError("field must be 'country' or 'platform'")
        totals: Counter = Counter()
        for event in self._events:
            totals[getattr(event, field)] += event.count
        grand = sum(totals.values()) or 1
        return {key: {"downloads": value, "share_percent": round(value / grand * 100, 1)}
                for key, value in totals.most_common()}

    def daily_series(self, episode_id=None) -> list:
        per_day: dict[str, int] = defaultdict(int)
        for event in self._events:
            if episode_id is None or event.episode_id == episode_id:
                per_day[event.date] += event.count
        return [{"date": day, "downloads": per_day[day]} for day in sorted(per_day)]

    def weekly_totals(self) -> list:
        per_week: dict[str, int] = defaultdict(int)
        for event in self._events:
            iso = parse_date(event.date).isocalendar()
            per_week[f"{iso[0]}-W{iso[1]:02d}"] += event.count
        return [{"week": week, "downloads": per_week[week]} for week in sorted(per_week)]

    def growth(self) -> dict:
        series = self.daily_series()
        if len(series) < 2:
            return {"first_day": series[0]["downloads"] if series else 0,
                    "last_day": series[-1]["downloads"] if series else 0,
                    "change_percent": 0.0}
        half = len(series) // 2
        first_half = sum(row["downloads"] for row in series[:half]) or series[0]["downloads"]
        second_half = sum(row["downloads"] for row in series[half:])
        return {"first_period": first_half, "second_period": second_half,
                "change_percent": percentage_change(first_half, second_half)}

    def retention_estimate(self, checkpoints=(25, 50, 75, 100)) -> list:
        """Estimate audience retention from the overall completion rate."""
        completion = self.completion_rate() / 100
        curve = []
        for checkpoint in checkpoints:
            fraction = checkpoint / 100
            retained = round((1 - fraction * (1 - completion)) * 100, 1)
            curve.append({"checkpoint_percent": checkpoint, "retained_percent": retained})
        return curve

    def average_daily_downloads(self) -> float:
        series = self.daily_series()
        return round(safe_divide(sum(r["downloads"] for r in series), len(series)), 2)

    def best_day(self) -> dict:
        series = self.daily_series()
        return max(series, key=lambda r: r["downloads"]) if series else {"date": "", "downloads": 0}

    def summary(self) -> dict:
        return {
            "total_downloads": self.total_downloads(),
            "episodes_tracked": len(self.downloads_by_episode()),
            "completion_rate": self.completion_rate(),
            "average_daily_downloads": self.average_daily_downloads(),
            "best_day": self.best_day(),
            "growth": self.growth(),
            "top_episodes": self.top_episodes(),
            "by_platform": self.breakdown("platform"),
            "by_country": self.breakdown("country"),
        }

    def export(self) -> list:
        return [e.to_dict() for e in self._events]

    def import_events(self, rows: list) -> int:
        for row in rows:
            self._events.append(DownloadEvent.from_dict(row))
        return len(rows)
