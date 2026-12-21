"""API-like facade: one platform object plus a tiny method/path router.

The router accepts plain dict payloads and returns plain dicts, so it can be
mounted behind any HTTP framework later without changing domain code.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .analytics import AnalyticsService
from .config import PlatformConfig
from .episodes import EpisodeService
from .guests import GuestService
from .monetization import MonetizationService
from .publishing import episode_notes, generate_json_feed, generate_rss, social_post
from .reporting import platform_report_markdown, show_report_markdown
from .search import SearchIndex
from .shows import ShowService
from .storage import JsonRepository
from .transcripts import Transcript
from .validation import ConflictError, NotFoundError, ValidationError
from .workflow import WorkflowService


class PodcastPlatform:
    """Composes every subsystem and owns persistence of the whole state."""

    def __init__(self, config: PlatformConfig | dict | None = None):
        self.config = (config if isinstance(config, PlatformConfig)
                       else PlatformConfig.from_dict(config))
        self.shows = ShowService()
        self.episodes = EpisodeService(self.config.max_episode_duration_seconds)
        self.guests = GuestService()
        self.analytics = AnalyticsService()
        self.monetization = MonetizationService(self.config.currency)
        self.workflow = WorkflowService()
        self.search_index = SearchIndex()

    # -- convenience wrappers -------------------------------------------------
    def create_show(self, **kwargs):
        return self.shows.create_show(**kwargs)

    def create_episode(self, show_id, **kwargs):
        self.shows.get_show(show_id)  # raises when the show does not exist
        return self.episodes.create_episode(show_id, **kwargs)

    def publish_episode(self, episode_id, **kwargs):
        episode = self.episodes.publish(episode_id, **kwargs)
        self.rebuild_search_index()
        return episode

    def rebuild_search_index(self) -> int:
        self.search_index.clear()
        count = self.search_index.index_shows(self.shows.list_shows())
        count += self.search_index.index_episodes(self.episodes.list_episodes())
        return count

    def search(self, query: str, limit: int = 10) -> list:
        if self.search_index.document_count() == 0:
            self.rebuild_search_index()
        return self.search_index.search(query, limit=limit)

    def rss_feed(self, show_id: str) -> str:
        show = self.shows.get_show(show_id)
        return generate_rss(show, self.episodes.list_episodes(show_id=show_id), self.config)

    def summary(self) -> dict:
        analytics = self.analytics.summary()
        return {
            "site_name": self.config.site_name,
            "shows": self.shows.count(),
            "episodes": self.episodes.count(),
            "published_episodes": len(self.episodes.published()),
            "guests": self.guests.count(),
            "total_duration_seconds": self.episodes.total_duration_seconds(),
            "total_downloads": analytics["total_downloads"],
            "completion_rate": analytics["completion_rate"],
            "total_revenue": self.monetization.total_revenue(),
            "currency": self.config.currency,
            "top_episodes": analytics["top_episodes"],
        }

    def report_markdown(self) -> str:
        return platform_report_markdown(self.summary())

    def show_report(self, show_id: str) -> str:
        show = self.shows.get_show(show_id)
        return show_report_markdown(
            show, self.episodes.list_episodes(show_id=show_id), self.analytics.summary())

    def seed_demo(self) -> dict:
        """Create a small realistic catalogue; used by the CLI demo command."""
        show = self.create_show(
            title="Signals and Stories",
            description="Weekly conversations about technology, design and the people building both.",
            host="Alex Rivera", category="technology", language="en",
            website_url="https://podcasts.example.com/signals",
            author_email="hello@example.com", tags=["technology", "interviews"])
        guest = self.guests.create_guest(
            "Priya Nair", email="priya@example.com",
            bio="Machine learning engineer working on audio tools.",
            expertise=["machine-learning", "audio"], available_dates=["2026-01-15"])
        self.guests.invite(guest.id)
        self.guests.confirm(guest.id)
        first = self.create_episode(
            show.id, title="How Audio Models Learn to Listen",
            description="Priya Nair explains modern audio models and what they hear.",
            number=1, duration_seconds=2700,
            audio_url="https://podcasts.example.com/audio/ep1.mp3",
            guest_ids=[guest.id], tags=["audio", "machine-learning"])
        self.episodes.add_segment(first.id, "Introduction", 0, 180, "intro")
        self.episodes.add_segment(first.id, "Interview", 180, 2100, "interview")
        self.episodes.add_segment(first.id, "Closing", 2280, 420, "outro")
        self.episodes.update_episode(
            first.id, transcript="[00:00] Alex: Welcome to Signals and Stories.\n"
                                 "[00:20] Priya: Thanks for having me, audio models are fascinating.")
        self.publish_episode(first.id, publish_date="2026-01-06")
        second = self.create_episode(
            show.id, title="Designing Calm Technology",
            description="Why the best tools ask for less of your attention.",
            number=2, duration_seconds=2100,
            audio_url="https://podcasts.example.com/audio/ep2.mp3",
            tags=["design", "technology"])
        self.publish_episode(second.id, publish_date="2026-01-13")
        self.workflow.create_checklist(first.id, assignee="Alex Rivera")
        sponsor = self.monetization.create_sponsor(
            "Northwind Audio", contact_email="ads@northwind.example.com",
            cpm_rate=25.0, budget=5000.0)
        slot = self.monetization.book_slot(first.id, sponsor.id, "pre-roll", 30, 60)
        self.monetization.record_impressions(slot.id, 12000)
        for day, count, completed in [("2026-01-06", 800, 520), ("2026-01-07", 650, 410),
                                      ("2026-01-13", 900, 610), ("2026-01-14", 700, 470)]:
            episode_id = first.id if day < "2026-01-13" else second.id
            self.analytics.record(episode_id, day, count, country="US",
                                  platform="web", completed=completed)
            self.episodes.record_downloads(episode_id, count)
        self.rebuild_search_index()
        return {"show_id": show.id, "guest_id": guest.id,
                "episode_ids": [first.id, second.id], "sponsor_id": sponsor.id}

    # -- persistence ----------------------------------------------------------
    def export_state(self) -> dict:
        return {
            "config": self.config.to_dict(),
            "shows": self.shows.export(),
            "episodes": self.episodes.export(),
            "guests": self.guests.export(),
            "analytics_events": self.analytics.export(),
            "monetization": self.monetization.export(),
            "workflow": self.workflow.export(),
        }

    def import_state(self, state: dict) -> None:
        if state.get("config"):
            self.config = PlatformConfig.from_dict(state["config"])
        self.shows.import_shows(state.get("shows", []))
        self.episodes.import_episodes(state.get("episodes", []))
        self.guests.import_guests(state.get("guests", []))
        self.analytics.import_events(state.get("analytics_events", []))
        self.monetization.import_data(state.get("monetization", {}))
        self.workflow.import_data(state.get("workflow", {}))
        self.rebuild_search_index()

    def save(self, path) -> Path:
        return JsonRepository(path).save_all(self.export_state())

    @classmethod
    def load(cls, path) -> "PodcastPlatform":
        state = JsonRepository(path).load_all()
        platform = cls(state.get("config"))
        if state:
            platform.import_state(state)
        return platform


def _ok(data, status: int = 200) -> dict:
    return {"status": status, "data": data}


def handle_request(platform: PodcastPlatform, method: str, path: str,
                   payload: dict | None = None) -> dict:
    """Route a request like ``POST /episodes`` to the right subsystem."""
    method = str(method).upper()
    parsed = urlparse(path)
    route = parsed.path.rstrip("/") or "/"
    query = {key: values[0] for key, values in parse_qs(parsed.query).items()}
    payload = dict(payload or {})
    try:
        if method == "GET" and route == "/":
            return _ok({"service": platform.config.site_name, "summary": platform.summary()})
        if method == "GET" and route == "/shows":
            return _ok([s.to_dict() for s in platform.shows.list_shows(
                category=query.get("category"), language=query.get("language"))])
        if method == "POST" and route == "/shows":
            return _ok(platform.create_show(**payload).to_dict(), 201)
        match = re.fullmatch(r"/shows/([^/]+)", route)
        if method == "GET" and match:
            return _ok(platform.shows.get_show(match.group(1)).to_dict())
        match = re.fullmatch(r"/shows/([^/]+)/rss", route)
        if method == "GET" and match:
            return _ok({"content_type": "application/rss+xml",
                        "body": platform.rss_feed(match.group(1))})
        match = re.fullmatch(r"/shows/([^/]+)/feed\.json", route)
        if method == "GET" and match:
            show = platform.shows.get_show(match.group(1))
            return _ok(generate_json_feed(
                show, platform.episodes.list_episodes(show_id=show.id), platform.config))
        match = re.fullmatch(r"/shows/([^/]+)/report", route)
        if method == "GET" and match:
            return _ok({"content_type": "text/markdown",
                        "body": platform.show_report(match.group(1))})
        if method == "GET" and route == "/episodes":
            return _ok([e.to_dict() for e in platform.episodes.list_episodes(
                show_id=query.get("show_id"), status=query.get("status"))])
        if method == "POST" and route == "/episodes":
            show_id = payload.pop("show_id", None)
            if not show_id:
                raise ValidationError("show_id", "is required")
            return _ok(platform.create_episode(show_id, **payload).to_dict(), 201)
        match = re.fullmatch(r"/episodes/([^/]+)", route)
        if method == "GET" and match:
            return _ok(platform.episodes.get_episode(match.group(1)).to_dict())
        if method == "PATCH" and match:
            return _ok(platform.episodes.update_episode(match.group(1), **payload).to_dict())
        match = re.fullmatch(r"/episodes/([^/]+)/publish", route)
        if method == "POST" and match:
            return _ok(platform.publish_episode(match.group(1), **payload).to_dict())
        match = re.fullmatch(r"/episodes/([^/]+)/notes", route)
        if method == "GET" and match:
            episode = platform.episodes.get_episode(match.group(1))
            show = platform.shows.get_show(episode.show_id)
            guests = [platform.guests.get_guest(g) for g in episode.guest_ids]
            return _ok({"content_type": "text/markdown",
                        "body": episode_notes(episode, show, guests),
                        "social_post": social_post(episode, show)})
        match = re.fullmatch(r"/episodes/([^/]+)/transcript", route)
        if method == "POST" and match:
            transcript = Transcript.parse_plain(payload.get("text", ""))
            platform.episodes.update_episode(match.group(1),
                                             transcript=transcript.to_plain())
            return _ok(transcript.summary())
        if method == "GET" and route == "/guests":
            return _ok([g.to_dict() for g in platform.guests.list_guests(query.get("status"))])
        if method == "POST" and route == "/guests":
            return _ok(platform.guests.create_guest(**payload).to_dict(), 201)
        if method == "GET" and route == "/analytics/summary":
            return _ok(platform.analytics.summary())
        if method == "POST" and route == "/analytics/downloads":
            return _ok(platform.analytics.record(**payload).to_dict(), 201)
        if method == "GET" and route == "/monetization/revenue":
            return _ok({"total_revenue": platform.monetization.total_revenue(),
                        "by_sponsor": platform.monetization.revenue_by_sponsor()})
        if method == "GET" and route == "/search":
            return _ok(platform.search(query.get("q", ""),
                                       limit=int(query.get("limit", 10))))
        if method == "GET" and route == "/report":
            return _ok({"content_type": "text/markdown", "body": platform.report_markdown()})
        return {"status": 404, "error": f"no route for {method} {route}"}
    except NotFoundError as exc:
        return {"status": 404, "error": str(exc)}
    except (ValidationError, ConflictError, ValueError, TypeError) as exc:
        return {"status": 400, "error": str(exc)}
