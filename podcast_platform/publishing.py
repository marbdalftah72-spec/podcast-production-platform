"""Publishing outputs: RSS feed, JSON feed, sitemap and episode notes."""
from __future__ import annotations

import json
from datetime import datetime
from email.utils import format_datetime
from xml.sax.saxutils import escape

from .config import PlatformConfig
from .utils import format_duration, slugify, truncate

MIME_TYPES = {"mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/x-m4a",
              "ogg": "audio/ogg", "flac": "audio/flac", "aac": "audio/aac"}


def _as_dict(record) -> dict:
    return record.to_dict() if hasattr(record, "to_dict") else dict(record)


def _rfc822(date_text: str) -> str:
    if not date_text:
        return format_datetime(datetime(2024, 1, 1))
    parsed = datetime.fromisoformat(str(date_text)[:10])
    return format_datetime(parsed)


def generate_rss(show, episodes: list, config: PlatformConfig | None = None) -> str:
    """Build a podcast RSS 2.0 feed with iTunes-style tags."""
    config = (config or PlatformConfig()).validate()
    show = _as_dict(show)
    show_slug = show.get("slug") or slugify(show["title"])
    published = [e for e in (_as_dict(e) for e in episodes)
                 if e.get("status") == "published"]
    published.sort(key=lambda e: e.get("publish_date", ""), reverse=True)
    published = published[:config.rss_item_limit]
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">',
        "  <channel>",
        f"    <title>{escape(show['title'])}</title>",
        f"    <link>{escape(show.get('website_url') or config.feed_url(show_slug))}</link>",
        f"    <description>{escape(show.get('description', ''))}</description>",
        f"    <language>{escape(show.get('language', 'en'))}</language>",
        f"    <itunes:author>{escape(show.get('host', ''))}</itunes:author>",
        f"    <itunes:category text=\"{escape(show.get('category', 'other').title())}\"/>",
        f"    <itunes:explicit>{'true' if show.get('explicit') else 'false'}</itunes:explicit>",
    ]
    if show.get("artwork_url"):
        lines.append(f'    <itunes:image href="{escape(show["artwork_url"], {chr(34): "&quot;"})}"/>')
    for episode in published:
        episode_slug = episode.get("slug") or slugify(episode["title"])
        page_url = config.episode_url(show_slug, episode_slug)
        mime = MIME_TYPES.get(episode.get("audio_format", "mp3"), "audio/mpeg")
        length = int(float(episode.get("file_size_mb") or 0) * 1_000_000)
        lines += [
            "    <item>",
            f"      <title>{escape(episode['title'])}</title>",
            f"      <link>{escape(page_url)}</link>",
            f"      <guid isPermaLink=\"false\">{escape(episode['id'])}</guid>",
            f"      <description>{escape(episode.get('description', ''))}</description>",
            f"      <pubDate>{_rfc822(episode.get('publish_date', ''))}</pubDate>",
            f"      <itunes:duration>{format_duration(episode.get('duration_seconds', 0))}</itunes:duration>",
            f"      <itunes:episode>{episode.get('number', 1)}</itunes:episode>",
            f"      <itunes:season>{episode.get('season', 1)}</itunes:season>",
            f"      <itunes:explicit>{'true' if episode.get('explicit') else 'false'}</itunes:explicit>",
            f'      <enclosure url="{escape(episode.get("audio_url", ""), {chr(34): "&quot;"})}" '
            f'length="{length}" type="{mime}"/>',
            "    </item>",
        ]
    lines += ["  </channel>", "</rss>", ""]
    return "\n".join(lines)


def generate_json_feed(show, episodes: list, config: PlatformConfig | None = None) -> dict:
    config = (config or PlatformConfig()).validate()
    show = _as_dict(show)
    show_slug = show.get("slug") or slugify(show["title"])
    items = []
    for raw in episodes:
        episode = _as_dict(raw)
        if episode.get("status") != "published":
            continue
        items.append({
            "id": episode["id"], "title": episode["title"],
            "url": config.episode_url(show_slug, episode.get("slug") or slugify(episode["title"])),
            "content_text": episode.get("description", ""),
            "date_published": episode.get("publish_date", ""),
            "attachments": [{"url": episode.get("audio_url", ""),
                             "mime_type": MIME_TYPES.get(episode.get("audio_format", "mp3"),
                                                         "audio/mpeg"),
                             "duration_in_seconds": episode.get("duration_seconds", 0)}],
        })
    return {"version": "https://jsonfeed.org/version/1.1", "title": show["title"],
            "home_page_url": show.get("website_url") or config.base_url,
            "feed_url": config.feed_url(show_slug), "items": items}


def generate_sitemap(shows: list, episodes: list,
                     config: PlatformConfig | None = None) -> str:
    config = (config or PlatformConfig()).validate()
    urls = [config.base_url + "/"]
    show_slugs = {}
    for raw in shows:
        show = _as_dict(raw)
        slug = show.get("slug") or slugify(show["title"])
        show_slugs[show["id"]] = slug
        urls.append(f"{config.base_url}/shows/{slug}")
    for raw in episodes:
        episode = _as_dict(raw)
        if episode.get("status") == "published" and episode.get("show_id") in show_slugs:
            urls.append(config.episode_url(
                show_slugs[episode["show_id"]],
                episode.get("slug") or slugify(episode["title"])))
    body = "\n".join(f"  <url><loc>{escape(url)}</loc></url>" for url in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{body}\n</urlset>\n")


def episode_notes(episode, show=None, guests: list | None = None) -> str:
    episode = _as_dict(episode)
    lines = [f"# {episode['title']}", ""]
    if show:
        lines.append(f"**Show:** {_as_dict(show)['title']}  ")
    lines += [f"**Episode:** S{episode.get('season', 1)} E{episode.get('number', 1)}  ",
              f"**Duration:** {format_duration(episode.get('duration_seconds', 0))}", "",
              episode.get("description", ""), ""]
    segments = episode.get("segments") or []
    if segments:
        lines += ["## Chapters", ""]
        for segment in segments:
            lines.append(f"- [{format_duration(segment.get('start_seconds', 0))}] "
                         f"{segment.get('title', 'Segment')}")
        lines.append("")
    if guests:
        lines += ["## Guests", ""]
        for guest in guests:
            guest = _as_dict(guest)
            lines.append(f"- **{guest['name']}** — {guest.get('bio', '')}")
        lines.append("")
    if episode.get("tags"):
        lines.append("Tags: " + ", ".join(f"#{tag}" for tag in episode["tags"]))
    return "\n".join(lines).strip() + "\n"


def social_post(episode, show=None, limit: int = 280) -> str:
    episode = _as_dict(episode)
    prefix = f"New episode: {episode['title']}"
    if show:
        prefix += f" on {_as_dict(show)['title']}"
    tags = " ".join(f"#{tag.replace('-', '')}" for tag in episode.get("tags", [])[:4])
    text = f"{prefix}. {truncate(episode.get('description', ''), 140)} {tags}".strip()
    return truncate(text, limit)


def feed_to_json_text(feed: dict) -> str:
    return json.dumps(feed, indent=2, ensure_ascii=False)
