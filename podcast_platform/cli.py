"""Command line interface.

Examples:
    python -m podcast_platform demo
    python -m podcast_platform --db data.json create-show --title "..." ...
    python -m podcast_platform --db data.json list-episodes
    python -m podcast_platform --db data.json rss show-1
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .api import PodcastPlatform, handle_request
from .audio import analyze_samples, sine_tone
from .scheduling import next_publish_dates
from .validation import ConflictError, NotFoundError, ValidationError

DEFAULT_DB = "podcast_platform_data.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="podcast-platform",
        description="Podcast Production Platform: shows, episodes, guests, "
                    "analytics, sponsors, feeds and reports.")
    parser.add_argument("--db", default=DEFAULT_DB,
                        help=f"JSON state file (default: {DEFAULT_DB})")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("demo", help="seed demo data and print a summary")
    sub.add_parser("summary", help="print platform summary as JSON")
    sub.add_parser("report", help="print the platform report in Markdown")
    sub.add_parser("list-shows", help="list all shows")
    sub.add_parser("list-episodes", help="list all episodes")
    sub.add_parser("list-guests", help="list all guests")
    sub.add_parser("analytics", help="print audience analytics as JSON")

    create_show = sub.add_parser("create-show", help="create a show")
    create_show.add_argument("--title", required=True)
    create_show.add_argument("--description", required=True)
    create_show.add_argument("--host", required=True)
    create_show.add_argument("--category", default="technology")
    create_show.add_argument("--language", default="en")
    create_show.add_argument("--website-url", default="")
    create_show.add_argument("--tags", default="")

    create_episode = sub.add_parser("create-episode", help="create an episode")
    create_episode.add_argument("--show-id", required=True)
    create_episode.add_argument("--title", required=True)
    create_episode.add_argument("--description", default="")
    create_episode.add_argument("--number", type=int, default=1)
    create_episode.add_argument("--season", type=int, default=1)
    create_episode.add_argument("--duration", default="0",
                                help="seconds, MM:SS, H:MM:SS or 45m")
    create_episode.add_argument("--audio-url", default="")
    create_episode.add_argument("--tags", default="")

    publish = sub.add_parser("publish", help="publish an episode")
    publish.add_argument("episode_id")
    publish.add_argument("--date", default=None)
    publish.add_argument("--audio-url", default=None)

    rss = sub.add_parser("rss", help="print the RSS feed for a show")
    rss.add_argument("show_id")

    notes = sub.add_parser("notes", help="print show notes for an episode")
    notes.add_argument("episode_id")

    search = sub.add_parser("search", help="search shows and episodes")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=10)

    schedule = sub.add_parser("schedule", help="show upcoming publish dates")
    schedule.add_argument("--weekday", default="wednesday")
    schedule.add_argument("--count", type=int, default=4)
    schedule.add_argument("--from", dest="start", default=None)

    audio = sub.add_parser("audio-check", help="analyse a generated test tone")
    audio.add_argument("--frequency", type=float, default=440.0)
    audio.add_argument("--seconds", type=float, default=1.0)
    audio.add_argument("--amplitude", type=float, default=0.5)

    export = sub.add_parser("export", help="export full state to a JSON file")
    export.add_argument("path")
    return parser


def _print_json(data) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    try:
        platform = PodcastPlatform.load(args.db) if Path(args.db).exists() \
            else PodcastPlatform()
        mutating = args.command in {"demo", "create-show", "create-episode", "publish"}

        if args.command == "demo":
            if platform.shows.count() == 0:
                platform.seed_demo()
            print(platform.report_markdown())
            _print_json(platform.summary())
        elif args.command == "summary":
            _print_json(platform.summary())
        elif args.command == "report":
            print(platform.report_markdown())
        elif args.command == "list-shows":
            _print_json([s.to_dict() for s in platform.shows.list_shows()])
        elif args.command == "list-episodes":
            _print_json([e.to_dict() for e in platform.episodes.list_episodes()])
        elif args.command == "list-guests":
            _print_json([g.to_dict() for g in platform.guests.list_guests()])
        elif args.command == "analytics":
            _print_json(platform.analytics.summary())
        elif args.command == "create-show":
            show = platform.create_show(
                title=args.title, description=args.description, host=args.host,
                category=args.category, language=args.language,
                website_url=args.website_url, tags=args.tags)
            _print_json(show.to_dict())
        elif args.command == "create-episode":
            episode = platform.create_episode(
                args.show_id, title=args.title, description=args.description,
                number=args.number, season=args.season,
                duration_seconds=args.duration, audio_url=args.audio_url,
                tags=args.tags)
            _print_json(episode.to_dict())
        elif args.command == "publish":
            episode = platform.publish_episode(
                args.episode_id, publish_date=args.date, audio_url=args.audio_url)
            _print_json(episode.to_dict())
        elif args.command == "rss":
            print(platform.rss_feed(args.show_id))
        elif args.command == "notes":
            response = handle_request(platform, "GET", f"/episodes/{args.episode_id}/notes")
            if response["status"] != 200:
                print(response["error"], file=sys.stderr)
                return 1
            print(response["data"]["body"])
        elif args.command == "search":
            _print_json(platform.search(args.query, limit=args.limit))
        elif args.command == "schedule":
            from datetime import date
            start = args.start or date.today().isoformat()
            for day in next_publish_dates(start, args.weekday, args.count):
                print(day.isoformat())
        elif args.command == "audio-check":
            samples = sine_tone(args.frequency, args.seconds, amplitude=args.amplitude)
            _print_json(analyze_samples(samples))
        elif args.command == "export":
            platform.save(args.path)
            print(f"exported state to {args.path}")
        else:  # pragma: no cover - argparse restricts choices
            parser.print_help()
            return 2

        if mutating:
            platform.save(args.db)
        return 0
    except (ValidationError, ConflictError, NotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
