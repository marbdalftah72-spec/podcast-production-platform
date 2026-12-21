"""Show catalogue service."""
from __future__ import annotations

from datetime import date

from .models import Show
from .utils import slugify
from .validation import (ConflictError, NotFoundError, require_nonempty,
                         validate_category, validate_email, validate_language,
                         validate_tags, validate_url)


class ShowService:
    def __init__(self):
        self._shows: dict[str, Show] = {}
        self._counter = 0

    def _next_id(self) -> str:
        self._counter += 1
        while f"show-{self._counter}" in self._shows:
            self._counter += 1
        return f"show-{self._counter}"

    def create_show(self, title, description, host, category="technology",
                    language="en", website_url="", artwork_url="",
                    explicit=False, author_email="", tags=None, show_id=None) -> Show:
        title = require_nonempty(title, "title", min_length=2, max_length=200)
        slug = slugify(title)
        if any(s.slug == slug for s in self._shows.values()):
            raise ConflictError(f"a show with slug {slug!r} already exists")
        show = Show(
            id=show_id or self._next_id(),
            title=title,
            description=require_nonempty(description, "description", min_length=10, max_length=4000),
            host=require_nonempty(host, "host", max_length=120),
            category=validate_category(category),
            language=validate_language(language),
            website_url=validate_url(website_url, "website_url", allow_empty=True),
            artwork_url=validate_url(artwork_url, "artwork_url", allow_empty=True),
            explicit=bool(explicit),
            author_email=validate_email(author_email) if author_email else "",
            created_at=date.today().isoformat(),
            tags=validate_tags(tags),
        )
        if show.id in self._shows:
            raise ConflictError(f"show id {show.id!r} already exists")
        self._shows[show.id] = show
        return show

    def get_show(self, show_id: str) -> Show:
        try:
            return self._shows[show_id]
        except KeyError:
            raise NotFoundError(f"show {show_id!r} not found") from None

    def get_by_slug(self, slug: str) -> Show:
        for show in self._shows.values():
            if show.slug == slug:
                return show
        raise NotFoundError(f"show with slug {slug!r} not found")

    def list_shows(self, category=None, language=None) -> list:
        shows = list(self._shows.values())
        if category:
            shows = [s for s in shows if s.category == validate_category(category)]
        if language:
            shows = [s for s in shows if s.language == validate_language(language)]
        return sorted(shows, key=lambda s: s.title.lower())

    def update_show(self, show_id: str, **changes) -> Show:
        show = self.get_show(show_id)
        allowed = {"title", "description", "host", "category", "language",
                   "website_url", "artwork_url", "explicit", "author_email", "tags"}
        unknown = set(changes) - allowed
        if unknown:
            raise ConflictError(f"unknown show fields: {sorted(unknown)}")
        for key, value in changes.items():
            if key == "category":
                value = validate_category(value)
            elif key == "language":
                value = validate_language(value)
            elif key in ("website_url", "artwork_url"):
                value = validate_url(value, key, allow_empty=True)
            elif key == "author_email":
                value = validate_email(value) if value else ""
            elif key == "tags":
                value = validate_tags(value)
            elif key in ("title", "description", "host"):
                value = require_nonempty(value, key, max_length=4000)
            setattr(show, key, value)
        return show

    def delete_show(self, show_id: str) -> Show:
        show = self.get_show(show_id)
        del self._shows[show_id]
        return show

    def search_shows(self, query: str) -> list:
        needle = str(query).strip().lower()
        if not needle:
            return self.list_shows()
        return [s for s in self.list_shows()
                if needle in s.title.lower() or needle in s.description.lower()
                or needle in s.host.lower() or needle in " ".join(s.tags)]

    def count(self) -> int:
        return len(self._shows)

    def categories_summary(self) -> dict:
        summary: dict[str, int] = {}
        for show in self._shows.values():
            summary[show.category] = summary.get(show.category, 0) + 1
        return dict(sorted(summary.items()))

    def export(self) -> list:
        return [s.to_dict() for s in self.list_shows()]

    def import_shows(self, rows: list) -> int:
        imported = 0
        for row in rows:
            show = Show.from_dict(row)
            self._shows[show.id] = show
            imported += 1
        return imported
